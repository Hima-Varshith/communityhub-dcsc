import os
from datetime import timedelta

from fastapi.responses import JSONResponse

from app.db import connect
from app.events import queue_notification, queue_waitlist_check


def conflict(code: str, message: str, status_code: int = 409) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"detail": {"code": code, "message": message}},
    )


def lock_listing_and_expire(conn, listing_id: int) -> tuple[dict | None, object]:
    # All reservation transitions take the listing lock first. clock_timestamp()
    # is read after the lock, so waiting for another transaction cannot make it stale.
    listing = conn.execute(
        "SELECT * FROM listings WHERE id = %s FOR UPDATE", (listing_id,)
    ).fetchone()
    if listing is None:
        return None, None
    current_time = conn.execute("SELECT clock_timestamp() AS value").fetchone()["value"]
    expired = conn.execute(
        """
        UPDATE reservations
        SET status = 'EXPIRED', updated_at = %s
        WHERE listing_id = %s AND status = 'PENDING' AND expires_at <= %s
        RETURNING id
        """,
        (current_time, listing_id, current_time),
    ).fetchall()
    if expired:
        count = len(expired)
        conn.execute(
            "UPDATE listings SET allocated_count = allocated_count - %s WHERE id = %s",
            (count, listing_id),
        )
        conn.execute(
            """
            UPDATE waitlist_entries SET status = 'CANCELLED', updated_at = %s
            WHERE reservation_id = ANY(%s) AND status = 'OFFERED'
            """,
            (current_time, [row["id"] for row in expired]),
        )
        listing["allocated_count"] -= count
        queue_waitlist_check(conn, listing_id)
    return listing, current_time


def reserve(listing_id: int, user_id: int) -> dict | JSONResponse:
    with connect() as conn:
        listing, current_time = lock_listing_and_expire(conn, listing_id)
        if listing is None:
            return conflict("NOT_FOUND", "Listing not found.", 404)
        if listing["owner_id"] == user_id:
            return conflict("OWNER_RESERVATION", "Owners cannot reserve their own listing.")
        existing = conn.execute(
            """
            SELECT id FROM reservations
            WHERE listing_id = %s AND user_id = %s AND status IN ('PENDING', 'CONFIRMED')
            """,
            (listing_id, user_id),
        ).fetchone()
        if existing:
            return conflict("ALREADY_RESERVED", "You already have an active reservation.")
        waitlisted = conn.execute(
            """
            SELECT id FROM waitlist_entries
            WHERE listing_id = %s AND user_id = %s AND status IN ('WAITING', 'OFFERED')
            """,
            (listing_id, user_id),
        ).fetchone()
        if waitlisted:
            return conflict("ALREADY_WAITLISTED", "You are already on this waitlist.")
        waiting = conn.execute(
            "SELECT id FROM waitlist_entries WHERE listing_id = %s AND status = 'WAITING' LIMIT 1",
            (listing_id,),
        ).fetchone()
        if waiting:
            return conflict("WAITLIST_PRIORITY", "Existing waitlist entries have priority.")
        if listing["allocated_count"] >= listing["capacity"]:
            return conflict("FULL", "No capacity is available; join the waitlist.")
        updated = conn.execute(
            """
            UPDATE listings SET allocated_count = allocated_count + 1
            WHERE id = %s AND allocated_count < capacity RETURNING id
            """,
            (listing_id,),
        ).fetchone()
        if updated is None:
            return conflict("FULL", "No capacity is available; join the waitlist.")
        deadline = current_time + timedelta(minutes=int(os.getenv("HOLD_MINUTES", "10")))
        return conn.execute(
            """
            INSERT INTO reservations (listing_id, user_id, status, expires_at)
            VALUES (%s, %s, 'PENDING', %s)
            RETURNING id, listing_id, user_id, status, expires_at, created_at, updated_at
            """,
            (listing_id, user_id, deadline),
        ).fetchone()


def reservation_action(reservation_id: int, user_id: int, action: str) -> dict | JSONResponse:
    with connect() as conn:
        locator = conn.execute(
            "SELECT listing_id FROM reservations WHERE id = %s", (reservation_id,)
        ).fetchone()
        if locator is None:
            return conflict("NOT_FOUND", "Reservation not found.", 404)
        listing, current_time = lock_listing_and_expire(conn, locator["listing_id"])
        reservation = conn.execute(
            "SELECT * FROM reservations WHERE id = %s FOR UPDATE", (reservation_id,)
        ).fetchone()
        if reservation["user_id"] != user_id:
            return conflict("FORBIDDEN", "This reservation belongs to another user.", 403)
        if action == "confirm":
            if reservation["status"] == "CONFIRMED":
                return reservation
            if reservation["status"] != "PENDING":
                return conflict("INVALID_STATE", "This reservation cannot be confirmed.")
            # The listing lock and fresh timestamp make this check atomic with expiry.
            if reservation["expires_at"] <= current_time:
                return conflict("EXPIRED", "This hold has expired.")
            reservation = conn.execute(
                """
                UPDATE reservations SET status = 'CONFIRMED', updated_at = %s
                WHERE id = %s RETURNING *
                """,
                (current_time, reservation_id),
            ).fetchone()
            conn.execute(
                """
                UPDATE waitlist_entries SET status = 'FULFILLED', updated_at = %s
                WHERE reservation_id = %s AND status = 'OFFERED'
                """,
                (current_time, reservation_id),
            )
            queue_notification(conn, reservation, "RESERVATION_CONFIRMED")
            return reservation
        if reservation["status"] == "CANCELLED":
            return reservation
        if reservation["status"] == "EXPIRED":
            return conflict("INVALID_STATE", "An expired reservation cannot be cancelled.")
        reservation = conn.execute(
            """
            UPDATE reservations SET status = 'CANCELLED', updated_at = %s
            WHERE id = %s RETURNING *
            """,
            (current_time, reservation_id),
        ).fetchone()
        conn.execute(
            "UPDATE listings SET allocated_count = allocated_count - 1 WHERE id = %s",
            (listing["id"],),
        )
        conn.execute(
            """
            UPDATE waitlist_entries SET status = 'CANCELLED', updated_at = %s
            WHERE reservation_id = %s AND status = 'OFFERED'
            """,
            (current_time, reservation_id),
        )
        queue_notification(conn, reservation, "RESERVATION_CANCELLED")
        queue_waitlist_check(conn, listing["id"])
        return reservation


def join_waitlist(listing_id: int, user_id: int) -> dict | JSONResponse:
    with connect() as conn:
        listing, _ = lock_listing_and_expire(conn, listing_id)
        if listing is None:
            return conflict("NOT_FOUND", "Listing not found.", 404)
        if listing["owner_id"] == user_id:
            return conflict("OWNER_WAITLIST", "Owners cannot join their own waitlist.")
        active_reservation = conn.execute(
            """
            SELECT id FROM reservations
            WHERE listing_id = %s AND user_id = %s AND status IN ('PENDING', 'CONFIRMED')
            """,
            (listing_id, user_id),
        ).fetchone()
        if active_reservation:
            return conflict("ALREADY_RESERVED", "You already have an active reservation.")
        existing = conn.execute(
            """
            SELECT id FROM waitlist_entries
            WHERE listing_id = %s AND user_id = %s AND status IN ('WAITING', 'OFFERED')
            """,
            (listing_id, user_id),
        ).fetchone()
        if existing:
            return conflict("ALREADY_WAITLISTED", "You are already on this waitlist.")
        waiting = conn.execute(
            "SELECT id FROM waitlist_entries WHERE listing_id = %s AND status = 'WAITING' LIMIT 1",
            (listing_id,),
        ).fetchone()
        if listing["allocated_count"] < listing["capacity"] and waiting is None:
            return conflict("CAPACITY_AVAILABLE", "Capacity is available; reserve directly.")
        entry = conn.execute(
            """
            INSERT INTO waitlist_entries (listing_id, user_id, status)
            VALUES (%s, %s, 'WAITING')
            RETURNING id, listing_id, user_id, status, reservation_id, created_at
            """,
            (listing_id, user_id),
        ).fetchone()
        entry["position"] = conn.execute(
            "SELECT count(*) AS value FROM waitlist_entries WHERE listing_id = %s AND status = 'WAITING'",
            (listing_id,),
        ).fetchone()["value"]
        if listing["allocated_count"] < listing["capacity"]:
            queue_waitlist_check(conn, listing_id)
        return entry


def my_reservations(user_id: int) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            SELECT r.id, r.listing_id, l.title AS listing_title, r.user_id,
                   r.status, r.expires_at, r.created_at, r.updated_at
            FROM reservations r JOIN listings l ON l.id = r.listing_id
            WHERE r.user_id = %s ORDER BY r.created_at DESC, r.id DESC
            """,
            (user_id,),
        ).fetchall()


def my_waitlist(user_id: int) -> list[dict]:
    with connect() as conn:
        return conn.execute(
            """
            SELECT w.id, w.listing_id, l.title AS listing_title, w.user_id,
                   w.status, w.reservation_id,
                   w.created_at,
                   CASE WHEN w.status = 'WAITING' THEN (
                       SELECT count(*) FROM waitlist_entries older
                       WHERE older.listing_id = w.listing_id AND older.status = 'WAITING'
                       AND (older.created_at, older.id) <= (w.created_at, w.id)
                   ) ELSE NULL END AS position
            FROM waitlist_entries w JOIN listings l ON l.id = w.listing_id
            WHERE w.user_id = %s
            ORDER BY w.created_at DESC, w.id DESC
            """,
            (user_id,),
        ).fetchall()
