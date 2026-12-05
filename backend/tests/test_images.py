from app import images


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
