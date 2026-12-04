import os

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy.engine import make_url

from app.auth import create_token, hash_password
from app.db import connect
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def test_database():
    original = os.environ["DATABASE_URL"]
    parsed = make_url(original)
    test_name = f"{parsed.database}_test"
    admin_url = parsed.set(database="postgres").render_as_string(hide_password=False)
    admin_url = admin_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(admin_url, autocommit=True) as admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (test_name,)
        ).fetchone()
        if exists is None:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(test_name)))
    os.environ["DATABASE_URL"] = parsed.set(database=test_name).render_as_string(
        hide_password=False
    )
    command.upgrade(Config("alembic.ini"), "head")
    yield
    os.environ["DATABASE_URL"] = original


@pytest.fixture(autouse=True)
def clean_database(test_database, monkeypatch):
    monkeypatch.setenv("CACHE_ENABLED", "0")
    with connect() as conn:
        conn.execute(
            "TRUNCATE notifications, outbox_events, waitlist_entries, reservations, listings, users RESTART IDENTITY CASCADE"
        )


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def user():
    def create(email: str) -> tuple[int, dict[str, str]]:
        with connect() as conn:
            record = conn.execute(
                """
                INSERT INTO users (email, display_name, password_hash)
                VALUES (%s, %s, %s) RETURNING id
                """,
                (email, email.split("@")[0], hash_password("test-password")),
            ).fetchone()
        token, _ = create_token(record["id"])
        return record["id"], {"Authorization": f"Bearer {token}"}

    return create


@pytest.fixture
def item_listing(client, user):
    owner_id, owner_headers = user("owner@example.test")
    response = client.post(
        "/listings",
        headers=owner_headers,
        json={
            "category": "ITEM",
            "offer_mode": "DONATE",
            "title": "Desk lamp",
            "description": "Works well",
            "capacity": 1,
        },
    )
    assert response.status_code == 201, response.text
    return response.json(), owner_id, owner_headers
