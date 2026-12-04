import uuid

from psycopg.types.json import Jsonb


def enqueue(conn, event_type: str, payload: dict) -> str:
    event_id = str(uuid.uuid4())
    conn.execute(
        """
        INSERT INTO outbox_events (event_id, event_type, payload)
        VALUES (%s, %s, %s)
        """,
        (event_id, event_type, Jsonb(payload)),
    )
    return event_id


def queue_waitlist_check(conn, listing_id: int) -> None:
    enqueue(conn, "WAITLIST_CHECK", {"listing_id": listing_id})


def queue_notification(conn, reservation: dict, kind: str) -> None:
    enqueue(
        conn,
        "NOTIFICATION_REQUESTED",
        {
            "user_id": reservation["user_id"],
            "listing_id": reservation["listing_id"],
            "reservation_id": reservation["id"],
            "kind": kind,
        },
    )
