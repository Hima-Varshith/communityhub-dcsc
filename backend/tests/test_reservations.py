import os
from datetime import datetime, timedelta, timezone

import jwt

from app.db import connect


def test_login_listing_categories_and_validation(client, user):
    user_id, headers = user("alex@example.test")
    login = client.post(
        "/auth/login", json={"email": "alex@example.test", "password": "test-password"}
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == user_id
    assert client.post("/auth/login", json={"email": "alex@example.test", "password": "bad"}).status_code == 401
    assert client.post("/listings", json={"category": "ITEM"}).status_code == 401
    missing_expiry = jwt.encode({"sub": str(user_id)}, os.environ["APP_SECRET"], algorithm="HS256")
    assert client.get("/me/reservations", headers={"Authorization": f"Bearer {missing_expiry}"}).status_code == 401

    begins = datetime.now(timezone.utc) + timedelta(days=1)
    for category in ("SERVICE", "ACTIVITY"):
        created = client.post(
            "/listings",
            headers=headers,
            json={
                "category": category,
                "title": f"{category} slot",
                "description": "One time slot",
                "capacity": 2,
                "starts_at": begins.isoformat(),
                "ends_at": (begins + timedelta(hours=1)).isoformat(),
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["available_count"] == 2
        assert created.json()["confirmed_count"] == 0
        assert created.json()["location"] is None
        assert client.get(f"/listings?category={category}").json()[0]["id"] == created.json()["id"]
    invalid = client.post(
        "/listings",
        headers=headers,
        json={"category": "ITEM", "title": "Bad item", "description": "x", "capacity": 1},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"]["code"] == "INVALID_INPUT"
    area = client.post("/listings", headers=headers, json={
        "category": "ITEM", "offer_mode": "DONATE", "title": "Pickup item",
        "description": "Available today", "capacity": 1, "location": "  Central Boulder  ",
    })
    assert area.status_code == 201, area.text
    assert area.json()["location"] == "Central Boulder"
    assert client.get(f"/listings/{area.json()['id']}").json()["location"] == "Central Boulder"


def test_listing_search_sort_and_pagination(client, item_listing):
    original, _, owner_headers = item_listing
    for title in ("Garden tools", "Bread basket"):
        response = client.post("/listings", headers=owner_headers, json={
            "category": "ITEM", "offer_mode": "DONATE", "title": title,
            "description": "Available nearby", "capacity": 1,
        })
        assert response.status_code == 201

    titles = [row["title"] for row in client.get("/listings?sort=title").json()]
    assert titles == ["Bread basket", "Desk lamp", "Garden tools"]
    assert [row["title"] for row in client.get("/listings?q=lamp").json()] == [original["title"]]
    assert [row["title"] for row in client.get("/listings?sort=title&limit=2&offset=2").json()] == ["Garden tools"]
    assert client.get("/listings?limit=101").status_code == 422


def test_my_activity_includes_listing_titles(client, user, item_listing):
    listing, _, _ = item_listing
    guest_id, guest_headers = user("activity-guest@example.test")
    _, waiting_headers = user("activity-waiter@example.test")
    assert client.post(f"/listings/{listing['id']}/reservations", headers=guest_headers).status_code == 201
    assert client.post(f"/listings/{listing['id']}/waitlist", headers=waiting_headers).status_code == 201
    with connect() as conn:
        conn.execute(
            """INSERT INTO notifications (user_id, listing_id, event_key, kind, message)
               VALUES (%s, %s, %s, 'WAITLIST_OFFERED', 'A hold is ready')""",
            (guest_id, listing["id"], "title-test"),
        )
    assert client.get("/me/reservations", headers=guest_headers).json()[0]["listing_title"] == listing["title"]
    assert client.get("/me/waitlist", headers=waiting_headers).json()[0]["listing_title"] == listing["title"]
    assert client.get("/me/notifications", headers=guest_headers).json()[0]["listing_title"] == listing["title"]


def test_waitlist_notification_reflects_current_reservation(client, user, item_listing):
    listing, _, _ = item_listing
    guest_id, guest_headers = user("offer-reader@example.test")
    hold = client.post(f"/listings/{listing['id']}/reservations", headers=guest_headers).json()
    with connect() as conn:
        conn.execute(
            """INSERT INTO notifications (user_id, listing_id, reservation_id, event_key, kind, message)
               VALUES (%s, %s, %s, 'offer-state-test', 'WAITLIST_OFFERED', 'Confirm your hold')""",
            (guest_id, listing["id"], hold["id"]),
        )
    pending = client.get("/me/notifications", headers=guest_headers).json()[0]
    assert pending["reservation_status"] == "PENDING"
    assert pending["reservation_expires_at"] is not None
    assert client.post(f"/reservations/{hold['id']}/confirm", headers=guest_headers).status_code == 200
    assert client.get("/me/notifications", headers=guest_headers).json()[0]["reservation_status"] == "CONFIRMED"
    assert client.post(f"/reservations/{hold['id']}/cancel", headers=guest_headers).status_code == 200
    assert client.get("/me/notifications", headers=guest_headers).json()[0]["reservation_status"] == "CANCELLED"


def test_reserve_confirm_cancel_and_waitlist_priority(client, user, item_listing):
    listing, _, owner_headers = item_listing
    listing_id = listing["id"]
    _, first_headers = user("first@example.test")
    _, next_headers = user("next@example.test")
    _, late_headers = user("late@example.test")

    assert client.post(f"/listings/{listing_id}/reservations", headers=owner_headers).status_code == 409
    first = client.post(f"/listings/{listing_id}/reservations", headers=first_headers)
    assert first.status_code == 201, first.text
    reservation_id = first.json()["id"]
    assert first.json()["status"] == "PENDING"
    assert client.get(f"/listings/{listing_id}").json()["confirmed_count"] == 0
    assert client.post(f"/listings/{listing_id}/reservations", headers=first_headers).status_code == 409
    assert client.post(f"/listings/{listing_id}/reservations", headers=next_headers).status_code == 409
    queued = client.post(f"/listings/{listing_id}/waitlist", headers=next_headers)
    assert queued.status_code == 201, queued.text
    assert queued.json()["position"] == 1
    assert client.post(f"/listings/{listing_id}/waitlist", headers=next_headers).status_code == 409
    assert client.post(f"/reservations/{reservation_id}/confirm", headers=next_headers).status_code == 403
    assert client.post(f"/reservations/{reservation_id}/confirm", headers=first_headers).json()["status"] == "CONFIRMED"
    assert client.get(f"/listings/{listing_id}").json()["confirmed_count"] == 1
    assert client.post(f"/reservations/{reservation_id}/confirm", headers=first_headers).status_code == 200
    assert len(client.get("/me/reservations", headers=first_headers).json()) == 1
    assert len(client.get("/me/waitlist", headers=next_headers).json()) == 1

    assert client.post(f"/reservations/{reservation_id}/cancel", headers=first_headers).json()["status"] == "CANCELLED"
    assert client.post(f"/reservations/{reservation_id}/cancel", headers=first_headers).status_code == 200
    blocked = client.post(f"/listings/{listing_id}/reservations", headers=late_headers)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "WAITLIST_PRIORITY"
    with connect() as conn:
        count = conn.execute("SELECT allocated_count FROM listings WHERE id = %s", (listing_id,)).fetchone()["allocated_count"]
    assert count == 0


def test_overdue_hold_cannot_confirm_and_releases_capacity(client, user, item_listing):
    listing, _, _ = item_listing
    _, first_headers = user("first@example.test")
    _, second_headers = user("second@example.test")
    first = client.post(f"/listings/{listing['id']}/reservations", headers=first_headers)
    assert first.status_code == 201
    with connect() as conn:
        conn.execute(
            "UPDATE reservations SET expires_at = clock_timestamp() - interval '1 second' WHERE id = %s",
            (first.json()["id"],),
        )
    expired = client.post(f"/reservations/{first.json()['id']}/confirm", headers=first_headers)
    assert expired.status_code == 409
    assert expired.json()["detail"]["code"] == "INVALID_STATE"
    second = client.post(f"/listings/{listing['id']}/reservations", headers=second_headers)
    assert second.status_code == 201
    with connect() as conn:
        rows = conn.execute(
            "SELECT status FROM reservations WHERE listing_id = %s ORDER BY id", (listing["id"],)
        ).fetchall()
    assert [row["status"] for row in rows] == ["EXPIRED", "PENDING"]
