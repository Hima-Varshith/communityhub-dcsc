import json
import logging
import os
import time
from datetime import timedelta

from app.broker import event_queue, failed_queue, open_channel, publish_bytes
from app.db import connect
from app.reservations import lock_listing_and_expire

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
logging.getLogger("pika").setLevel(logging.WARNING)


def promote_waitlist(conn, listing_id: int) -> int:
    listing, current_time = lock_listing_and_expire(conn, listing_id)
    if listing is None:
        return 0
    promoted = 0
    while listing["allocated_count"] < listing["capacity"]:
        entry = conn.execute(
            """
            SELECT id, user_id FROM waitlist_entries
            WHERE listing_id = %s AND status = 'WAITING'
            ORDER BY created_at, id LIMIT 1 FOR UPDATE
            """,
            (listing_id,),
        ).fetchone()
        if entry is None:
            break
        active = conn.execute(
            """
            SELECT id FROM reservations WHERE listing_id = %s AND user_id = %s
            AND status IN ('PENDING', 'CONFIRMED')
            """,
            (listing_id, entry["user_id"]),
        ).fetchone()
        if active:
            conn.execute(
                """
                UPDATE waitlist_entries SET status = 'CANCELLED', updated_at = %s
                WHERE id = %s
                """,
                (current_time, entry["id"]),
            )
            continue
        changed = conn.execute(
            """
            UPDATE listings SET allocated_count = allocated_count + 1
            WHERE id = %s AND allocated_count < capacity RETURNING id
            """,
            (listing_id,),
        ).fetchone()
        if changed is None:
            break
        deadline = current_time + timedelta(minutes=int(os.getenv("HOLD_MINUTES", "10")))
        reservation = conn.execute(
            """
            INSERT INTO reservations (listing_id, user_id, status, expires_at)
            VALUES (%s, %s, 'PENDING', %s) RETURNING id
            """,
            (listing_id, entry["user_id"], deadline),
        ).fetchone()
        conn.execute(
            """
            UPDATE waitlist_entries
            SET status = 'OFFERED', reservation_id = %s, updated_at = %s
            WHERE id = %s
            """,
            (reservation["id"], current_time, entry["id"]),
        )
        conn.execute(
            """
            INSERT INTO notifications
                (user_id, listing_id, reservation_id, event_key, kind, message)
            VALUES (%s, %s, %s, %s, 'WAITLIST_OFFERED', %s)
            ON CONFLICT (event_key) DO NOTHING
            """,
            (
                entry["user_id"], listing_id, reservation["id"],
                f"offer:{entry['id']}", "A place is available. Confirm your hold before it expires.",
            ),
        )
        listing["allocated_count"] += 1
        promoted += 1
    return promoted


def process_event(event: dict) -> None:
    if event.get("schema_version") != 1:
        raise ValueError("Unsupported event schema version")
    event_type = event.get("event_type")
    payload = event.get("payload")
    if not isinstance(payload, dict):
        raise ValueError("Invalid event payload")
    with connect() as conn:
        if event_type == "WAITLIST_CHECK":
            listing_id = int(payload["listing_id"])
            count = promote_waitlist(conn, listing_id)
            logger.info("waitlist_check event=%s listing=%s offers=%s", event.get("event_id"), listing_id, count)
        elif event_type == "NOTIFICATION_REQUESTED":
            kind = payload["kind"]
            if kind not in ("RESERVATION_CONFIRMED", "RESERVATION_CANCELLED"):
                raise ValueError("Unknown notification kind")
            message = (
                "Your reservation was confirmed."
                if kind == "RESERVATION_CONFIRMED"
                else "Your reservation was cancelled."
            )
            conn.execute(
                """
                INSERT INTO notifications
                    (user_id, listing_id, reservation_id, event_key, kind, message)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (event_key) DO NOTHING
                """,
                (
                    int(payload["user_id"]), int(payload["listing_id"]),
                    int(payload["reservation_id"]), str(event["event_id"]), kind, message,
                ),
            )
            logger.info("notification event=%s kind=%s", event.get("event_id"), kind)
        else:
            raise ValueError(f"Unknown event type: {event_type}")


def handle_delivery(channel, method, properties, body: bytes) -> None:
    try:
        event = json.loads(body)
        process_event(event)
    except Exception:
        logger.exception("Event processing failed")
        current_attempt = int((properties.headers or {}).get("attempt", 1))
        target = failed_queue() if current_attempt >= int(os.getenv("MAX_EVENT_ATTEMPTS", "3")) else event_queue()
        try:
            publish_bytes(channel, target, body, current_attempt + 1)
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:
            logger.exception("Could not republish failed event; requeueing original")
            channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return
    channel.basic_ack(delivery_tag=method.delivery_tag)


def consume_one(channel) -> bool:
    method, properties, body = channel.basic_get(queue=event_queue(), auto_ack=False)
    if method is None:
        return False
    handle_delivery(channel, method, properties, body)
    return True


def main() -> None:
    while True:
        try:
            connection, channel = open_channel()
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=event_queue(), on_message_callback=handle_delivery)
            logger.info("Worker consuming queue=%s", event_queue())
            channel.start_consuming()
        except Exception:
            logger.exception("Worker disconnected; reconnecting")
            time.sleep(2)
        finally:
            if "connection" in locals() and connection.is_open:
                connection.close()


if __name__ == "__main__":
    main()
