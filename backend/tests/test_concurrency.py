from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient

from app.db import connect
from app.main import app


def test_ten_simultaneous_requests_for_one_unit(user, item_listing):
    listing, _, _ = item_listing
    headers = [user(f"buyer{i}@example.test")[1] for i in range(10)]
    barrier = Barrier(len(headers))

    def attempt(auth):
        with TestClient(app) as client:
            barrier.wait(timeout=10)
            return client.post(f"/listings/{listing['id']}/reservations", headers=auth).status_code

    with ThreadPoolExecutor(max_workers=len(headers)) as pool:
        results = list(pool.map(attempt, headers))
    assert results.count(201) == 1
    assert results.count(409) == 9
    with connect() as conn:
        state = conn.execute(
            """
            SELECT l.capacity, l.allocated_count,
                   count(r.id) FILTER (WHERE r.status IN ('PENDING', 'CONFIRMED')) AS active
            FROM listings l LEFT JOIN reservations r ON r.listing_id = l.id
            WHERE l.id = %s GROUP BY l.id
            """,
            (listing["id"],),
        ).fetchone()
    assert state["capacity"] == state["allocated_count"] == state["active"] == 1


def test_confirmation_and_lazy_expiry_race(client, user, item_listing):
    listing, _, _ = item_listing
    _, first_headers = user("holder@example.test")
    _, second_headers = user("second@example.test")
    first = client.post(f"/listings/{listing['id']}/reservations", headers=first_headers)
    assert first.status_code == 201
    with connect() as conn:
        conn.execute(
            "UPDATE reservations SET expires_at = clock_timestamp() - interval '1 second' WHERE id = %s",
            (first.json()["id"],),
        )
    barrier = Barrier(2)

    def confirm():
        with TestClient(app) as local:
            barrier.wait(timeout=10)
            return local.post(f"/reservations/{first.json()['id']}/confirm", headers=first_headers).status_code

    def reserve():
        with TestClient(app) as local:
            barrier.wait(timeout=10)
            return local.post(f"/listings/{listing['id']}/reservations", headers=second_headers).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        confirm_result = pool.submit(confirm)
        reserve_result = pool.submit(reserve)
        assert confirm_result.result() == 409
        assert reserve_result.result() == 201
    with connect() as conn:
        state = conn.execute(
            """
            SELECT l.allocated_count,
                   count(r.id) FILTER (WHERE r.status IN ('PENDING', 'CONFIRMED')) AS active
            FROM listings l JOIN reservations r ON r.listing_id = l.id
            WHERE l.id = %s GROUP BY l.id
            """,
            (listing["id"],),
        ).fetchone()
    assert state["allocated_count"] == state["active"] == 1
