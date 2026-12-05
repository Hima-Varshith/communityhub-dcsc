import os
import uuid

from app import cache


def test_cached_listing_metadata_uses_live_postgres_capacity(client, user, item_listing, monkeypatch):
    namespace = f"communityhub.test.{uuid.uuid4()}"
    monkeypatch.setenv("CACHE_NAMESPACE", namespace)
    monkeypatch.setenv("CACHE_ENABLED", "1")
    listing, _, owner_headers = item_listing
    listing_id = listing["id"]

    assert client.get(f"/listings/{listing_id}").json()["available_count"] == 1
    redis_client = cache.client(os.environ["REDIS_URL"])
    assert redis_client.exists(f"{namespace}:listing:v1:{listing_id}")

    _, guest_headers = user("cache-guest@example.test")
    held = client.post(f"/listings/{listing_id}/reservations", headers=guest_headers)
    assert held.status_code == 201
    assert client.get(f"/listings/{listing_id}").json()["available_count"] == 0
    assert client.get("/listings").json()[0]["available_count"] == 0
    assert redis_client.exists(f"{namespace}:listing:v1:all")
    assert client.post(f"/reservations/{held.json()['id']}/confirm", headers=guest_headers).status_code == 200
    assert client.get(f"/listings/{listing_id}").json()["confirmed_count"] == 1
    assert client.get("/listings").json()[0]["confirmed_count"] == 1

    created = client.post("/listings", headers=owner_headers, json={
        "category": "ITEM", "offer_mode": "DONATE", "title": "Second item",
        "description": "Available", "capacity": 1,
    })
    assert created.status_code == 201
    assert not redis_client.exists(f"{namespace}:listing:v1:all")
    assert {row["id"] for row in client.get("/listings").json()} == {listing_id, created.json()["id"]}
