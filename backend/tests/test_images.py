from app import images
from app.db import connect
from app.seed import seed


def test_optional_image_upload_authorization_and_read(client, user, item_listing, monkeypatch):
    monkeypatch.delenv("GCS_BUCKET", raising=False)
    listing, _, owner_headers = item_listing
    listing_id = listing["id"]
    assert listing["image_path"] is None
    assert client.get(f"/listings/{listing_id}/image").status_code == 404

    _, other_headers = user("other-image@example.test")
    png = b"\x89PNG\r\n\x1a\n" + b"phase-five-image"
    files = {"file": ("sample.png", png, "image/png")}
    assert client.post(f"/listings/{listing_id}/image", headers=other_headers, files=files).status_code == 403
    assert client.post(f"/listings/{listing_id}/image", headers=owner_headers, files=files).status_code == 503

    monkeypatch.setenv("GCS_BUCKET", "test-bucket")
    assert client.post(
        f"/listings/{listing_id}/image", headers=owner_headers,
        files={"file": ("fake.png", b"not-an-image", "image/png")},
    ).status_code == 422

    stored = {}

    def fake_upload(name, data, content_type):
        stored[name] = (data, content_type)

    monkeypatch.setattr(images, "upload", fake_upload)
    monkeypatch.setattr(images, "download", lambda name: stored[name][0])
    response = client.post(f"/listings/{listing_id}/image", headers=owner_headers, files=files)
    assert response.status_code == 201, response.text
    assert response.json()["image_path"] == f"/listings/{listing_id}/image"
    assert list(stored.values()) == [(png, "image/png")]
    image_response = client.get(f"/listings/{listing_id}/image")
    assert image_response.status_code == 200
    assert image_response.content == png
    assert image_response.headers["content-type"] == "image/png"
    assert client.post(f"/listings/{listing_id}/image", headers=owner_headers, files=files).status_code == 409


def test_seeded_demo_images_and_reservations_are_repeatable(client, monkeypatch):
    monkeypatch.delenv("GCS_BUCKET", raising=False)
    seed()
    seed()
    listings = client.get("/listings").json()
    assert len(listings) == 6
    for listing in listings:
        assert listing["location"]
        assert listing["image_path"].startswith("/demo-images/")
        photo = client.get(listing["image_path"])
        assert photo.status_code == 200
        assert photo.headers["content-type"] == "image/jpeg"
        assert photo.content.startswith(b"\xff\xd8\xff")
    with connect() as conn:
        assert conn.execute("SELECT count(*) AS n FROM users WHERE email = 'hima@example.test'").fetchone()["n"] == 1
        assert conn.execute("SELECT count(*) AS n FROM reservations WHERE status = 'CONFIRMED'").fetchone()["n"] == 2
        assert conn.execute("SELECT count(*) AS n FROM waitlist_entries WHERE status = 'WAITING'").fetchone()["n"] == 1
        lamp = conn.execute("SELECT id, allocated_count FROM listings WHERE seed_key = 'lamp'").fetchone()
        assert lamp["allocated_count"] == 1
        conn.execute(
            "UPDATE listings SET image_object_name = 'demo-override', image_content_type = 'image/png' WHERE id = %s",
            (lamp["id"],),
        )
    assert client.get(f"/listings/{lamp['id']}").json()["image_path"] == f"/listings/{lamp['id']}/image"
