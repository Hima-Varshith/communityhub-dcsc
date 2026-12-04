import logging
import os
import time

from app.broker import event_queue, open_channel, publish
from app.db import connect
from app.events import queue_waitlist_check
from app.reservations import lock_listing_and_expire

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
logging.getLogger("pika").setLevel(logging.WARNING)


def expire_due(limit: int = 100) -> int:
    with connect() as conn:
        listing_ids = [
            row["listing_id"]
            for row in conn.execute(
                """
                SELECT DISTINCT listing_id FROM reservations
                WHERE status = 'PENDING' AND expires_at <= clock_timestamp()
                ORDER BY listing_id LIMIT %s
                """,
                (limit,),
            ).fetchall()
        ]
    for listing_id in listing_ids:
        with connect() as conn:
            lock_listing_and_expire(conn, listing_id)
    return len(listing_ids)


def reconcile_waiting(limit: int = 100) -> int:
    with connect() as conn:
        listing_ids = [
            row["id"]
            for row in conn.execute(
                """
                SELECT l.id FROM listings l
                WHERE l.allocated_count < l.capacity
                AND EXISTS (
                    SELECT 1 FROM waitlist_entries w
                    WHERE w.listing_id = l.id AND w.status = 'WAITING'
                )
                ORDER BY l.id LIMIT %s
                """,
                (limit,),
            ).fetchall()
        ]
    queued = 0
    for listing_id in listing_ids:
        with connect() as conn:
            listing, _ = lock_listing_and_expire(conn, listing_id)
            if listing is None or listing["allocated_count"] >= listing["capacity"]:
                continue
            recent = conn.execute(
                """
                SELECT id FROM outbox_events
                WHERE event_type = 'WAITLIST_CHECK'
                  AND payload->>'listing_id' = %s
                  AND created_at > clock_timestamp() - interval '30 seconds'
                LIMIT 1
                """,
                (str(listing_id),),
            ).fetchone()
            if recent is None:
                queue_waitlist_check(conn, listing_id)
                queued += 1
    return queued


def publish_outbox(channel, limit: int = 25) -> int:
    with connect() as conn:
        events = conn.execute(
            """
            SELECT id, event_id, event_type, schema_version, payload
            FROM outbox_events WHERE published_at IS NULL
            ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED
            """,
            (limit,),
        ).fetchall()
        for event in events:
            publish(
                channel,
                event_queue(),
                {
                    "event_id": str(event["event_id"]),
                    "event_type": event["event_type"],
                    "schema_version": event["schema_version"],
                    "payload": event["payload"],
                },
            )
            conn.execute(
                "UPDATE outbox_events SET published_at = clock_timestamp() WHERE id = %s",
                (event["id"],),
            )
    return len(events)


def run_cycle() -> tuple[int, int, int]:
    expired = expire_due()
    reconciled = reconcile_waiting()
    connection, channel = open_channel()
    try:
        published = publish_outbox(channel)
    finally:
        connection.close()
    return expired, reconciled, published


def main() -> None:
    interval = max(1, int(os.getenv("EXPIRY_POLL_SECONDS", "5")))
    while True:
        try:
            expired, reconciled, published = run_cycle()
            if expired or reconciled or published:
                logger.info(
                    "cycle expired_listings=%s reconciled=%s published=%s",
                    expired, reconciled, published,
                )
        except Exception:
            logger.exception("Scheduler cycle failed; retrying")
        time.sleep(interval)


if __name__ == "__main__":
    main()
