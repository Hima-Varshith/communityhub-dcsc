import json
import uuid

import pika

from app.broker import event_queue, open_channel, publish
from app.db import connect
from app.scheduler import expire_due, publish_outbox
from app.worker import consume_one, handle_delivery, process_event


def test_waitlist_offer_and_notifications_survive_duplicate_delivery(client, user, item_listing, monkeypatch):
    queue = f"communityhub.test.{uuid.uuid4()}"
    monkeypatch.setenv("RABBITMQ_QUEUE", queue)
    monkeypatch.setenv("RABBITMQ_FAILED_QUEUE", f"{queue}.failed")
    listing_id = item_listing[0]["id"]
    _, first_headers = user("first@example.test")
    _, next_headers = user("next@example.test")

    first = client.post(f"/listings/{listing_id}/reservations", headers=first_headers)
    assert first.status_code == 201
    assert client.post(f"/listings/{listing_id}/waitlist", headers=next_headers).status_code == 201
    assert client.post(f"/reservations/{first.json()['id']}/cancel", headers=first_headers).status_code == 200
    assert client.get("/me/notifications", headers=first_headers).json() == []

    connection, channel = open_channel()
    try:
        assert publish_outbox(channel) == 2
        while consume_one(channel):
            pass
        with connect() as conn:
            offer = conn.execute(
                "SELECT id, reservation_id FROM waitlist_entries WHERE listing_id = %s AND status = 'OFFERED'",
                (listing_id,),
            ).fetchone()
        assert offer is not None
        assert client.get("/me/waitlist", headers=next_headers).json()[0]["status"] == "OFFERED"
        assert [n["kind"] for n in client.get("/me/notifications", headers=next_headers).json()] == ["WAITLIST_OFFERED"]
        assert [n["kind"] for n in client.get("/me/notifications", headers=first_headers).json()] == ["RESERVATION_CANCELLED"]

        with connect() as conn:
            events = conn.execute(
                "SELECT event_id, event_type, schema_version, payload FROM outbox_events ORDER BY id"
            ).fetchall()
        for event in events:
            publish(channel, event_queue(), {
                "event_id": str(event["event_id"]),
                "event_type": event["event_type"],
                "schema_version": event["schema_version"],
                "payload": event["payload"],
            })
        while consume_one(channel):
            pass
        with connect() as conn:
            assert conn.execute("SELECT allocated_count FROM listings WHERE id = %s", (listing_id,)).fetchone()["allocated_count"] == 1
            assert conn.execute("SELECT count(*) AS n FROM notifications").fetchone()["n"] == 2
        assert client.post(f"/reservations/{offer['reservation_id']}/confirm", headers=next_headers).status_code == 200
        assert publish_outbox(channel) == 1
        while consume_one(channel):
            pass
        assert {n["kind"] for n in client.get("/me/notifications", headers=next_headers).json()} == {
            "WAITLIST_OFFERED", "RESERVATION_CONFIRMED"
        }
    finally:
        channel.queue_delete(queue=queue)
        channel.queue_delete(queue=f"{queue}.failed")
        connection.close()


def test_scheduler_expires_without_api_request_and_offers_next(client, user, item_listing, monkeypatch):
    queue = f"communityhub.test.{uuid.uuid4()}"
    monkeypatch.setenv("RABBITMQ_QUEUE", queue)
    monkeypatch.setenv("RABBITMQ_FAILED_QUEUE", f"{queue}.failed")
    listing_id = item_listing[0]["id"]
    _, first_headers = user("first@example.test")
    _, next_headers = user("next@example.test")
    first = client.post(f"/listings/{listing_id}/reservations", headers=first_headers).json()
    assert client.post(f"/listings/{listing_id}/waitlist", headers=next_headers).status_code == 201
    with connect() as conn:
        conn.execute(
            "UPDATE reservations SET expires_at = clock_timestamp() - interval '1 second' WHERE id = %s",
            (first["id"],),
        )
    assert expire_due() == 1
    connection, channel = open_channel()
    try:
        assert publish_outbox(channel) == 1
        while consume_one(channel):
            pass
        with connect() as conn:
            assert conn.execute("SELECT status FROM reservations WHERE id = %s", (first["id"],)).fetchone()["status"] == "EXPIRED"
            assert conn.execute("SELECT allocated_count FROM listings WHERE id = %s", (listing_id,)).fetchone()["allocated_count"] == 1
        assert client.get("/me/waitlist", headers=next_headers).json()[0]["status"] == "OFFERED"
    finally:
        channel.queue_delete(queue=queue)
        channel.queue_delete(queue=f"{queue}.failed")
        connection.close()


def test_invalid_event_moves_to_failed_queue_after_three_attempts(monkeypatch):
    queue = f"communityhub.test.{uuid.uuid4()}"
    failed = f"{queue}.failed"
    monkeypatch.setenv("RABBITMQ_QUEUE", queue)
    monkeypatch.setenv("RABBITMQ_FAILED_QUEUE", failed)
    connection, channel = open_channel()
    try:
        channel.basic_publish(
            exchange="", routing_key=queue, body=b"not-json",
            properties=pika.BasicProperties(delivery_mode=2, headers={"attempt": 1}),
            mandatory=True,
        )
        assert consume_one(channel)
        assert consume_one(channel)
        assert consume_one(channel)
        assert not consume_one(channel)
        method, properties, body = channel.basic_get(queue=failed, auto_ack=True)
        assert method is not None
        assert body == b"not-json"
        assert properties.headers["attempt"] == 4
    finally:
        channel.queue_delete(queue=queue)
        channel.queue_delete(queue=failed)
        connection.close()


def test_fifo_offer_expiry_and_rejoin_at_tail(client, user, item_listing, monkeypatch):
    queue = f"communityhub.test.{uuid.uuid4()}"
    monkeypatch.setenv("RABBITMQ_QUEUE", queue)
    monkeypatch.setenv("RABBITMQ_FAILED_QUEUE", f"{queue}.failed")
    listing_id = item_listing[0]["id"]
    _, holder = user("holder@example.test")
    _, first = user("first@example.test")
    _, second = user("second@example.test")
    _, third = user("third@example.test")
    held = client.post(f"/listings/{listing_id}/reservations", headers=holder).json()
    for auth in (first, second, third):
        assert client.post(f"/listings/{listing_id}/waitlist", headers=auth).status_code == 201
    assert client.post(f"/reservations/{held['id']}/cancel", headers=holder).status_code == 200

    connection, channel = open_channel()
    try:
        publish_outbox(channel)
        while consume_one(channel):
            pass
        first_entry = client.get("/me/waitlist", headers=first).json()[0]
        assert first_entry["status"] == "OFFERED"
        assert client.get("/me/waitlist", headers=second).json()[0]["status"] == "WAITING"
        with connect() as conn:
            conn.execute(
                "UPDATE reservations SET expires_at = clock_timestamp() - interval '1 second' WHERE id = %s",
                (first_entry["reservation_id"],),
            )
        assert expire_due() == 1
        publish_outbox(channel)
        while consume_one(channel):
            pass
        assert client.get("/me/waitlist", headers=first).json()[0]["status"] == "CANCELLED"
        assert client.get("/me/waitlist", headers=second).json()[0]["status"] == "OFFERED"
        assert client.get("/me/waitlist", headers=third).json()[0]["position"] == 1
        rejoined = client.post(f"/listings/{listing_id}/waitlist", headers=first)
        assert rejoined.status_code == 201
        assert rejoined.json()["position"] == 2
        with connect() as conn:
            state = conn.execute(
                """
                SELECT l.allocated_count, count(r.id) FILTER
                    (WHERE r.status IN ('PENDING', 'CONFIRMED')) AS active
                FROM listings l LEFT JOIN reservations r ON r.listing_id = l.id
                WHERE l.id = %s GROUP BY l.id
                """,
                (listing_id,),
            ).fetchone()
        assert state["allocated_count"] == state["active"] == 1
    finally:
        channel.queue_delete(queue=queue)
        channel.queue_delete(queue=f"{queue}.failed")
        connection.close()


def test_unacknowledged_message_redelivers_without_duplicate_offer(client, user, item_listing, monkeypatch):
    queue = f"communityhub.test.{uuid.uuid4()}"
    monkeypatch.setenv("RABBITMQ_QUEUE", queue)
    monkeypatch.setenv("RABBITMQ_FAILED_QUEUE", f"{queue}.failed")
    listing_id = item_listing[0]["id"]
    _, holder = user("holder@example.test")
    _, next_user = user("next@example.test")
    held = client.post(f"/listings/{listing_id}/reservations", headers=holder).json()
    assert client.post(f"/listings/{listing_id}/waitlist", headers=next_user).status_code == 201
    assert client.post(f"/reservations/{held['id']}/cancel", headers=holder).status_code == 200
    event = {"event_id": str(uuid.uuid4()), "event_type": "WAITLIST_CHECK", "schema_version": 1,
             "payload": {"listing_id": listing_id}}
    connection, channel = open_channel()
    publish(channel, event_queue(), event)
    method, properties, body = channel.basic_get(queue=queue, auto_ack=False)
    assert method is not None
    process_event(json.loads(body))  # Commit the offer, then simulate a crash before acknowledgment.
    connection.close()

    connection, channel = open_channel()
    try:
        method, properties, body = channel.basic_get(queue=queue, auto_ack=False)
        assert method is not None and method.redelivered
        handle_delivery(channel, method, properties, body)
        assert not consume_one(channel)
        with connect() as conn:
            assert conn.execute("SELECT allocated_count FROM listings WHERE id = %s", (listing_id,)).fetchone()["allocated_count"] == 1
            assert conn.execute(
                "SELECT count(*) AS n FROM waitlist_entries WHERE listing_id = %s AND status = 'OFFERED'",
                (listing_id,),
            ).fetchone()["n"] == 1
            assert conn.execute(
                "SELECT count(*) AS n FROM notifications WHERE listing_id = %s AND kind = 'WAITLIST_OFFERED'",
                (listing_id,),
            ).fetchone()["n"] == 1
    finally:
        channel.queue_delete(queue=queue)
        channel.queue_delete(queue=f"{queue}.failed")
        connection.close()
