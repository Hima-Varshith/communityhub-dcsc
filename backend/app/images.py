"""Private GCS storage for optional listing images."""

import os

from google.cloud import storage


MAX_IMAGE_BYTES = 5 * 1024 * 1024
IMAGE_TYPES = {
    "image/jpeg": ("jpg", lambda data: data.startswith(b"\xff\xd8\xff")),
    "image/png": ("png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": ("webp", lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP"),
}


def enabled() -> bool:
    return bool(os.getenv("GCS_BUCKET"))


def _blob(name: str):
    return storage.Client().bucket(os.environ["GCS_BUCKET"]).blob(name)


def upload(name: str, data: bytes, content_type: str) -> None:
    _blob(name).upload_from_string(
        data, content_type=content_type, if_generation_match=0, timeout=15,
    )


def download(name: str) -> bytes:
    return _blob(name).download_as_bytes(timeout=15)


def delete(name: str) -> None:
    _blob(name).delete(timeout=15)
