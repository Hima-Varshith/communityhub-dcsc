import os
from datetime import datetime, timedelta, timezone

from app.auth import hash_password
from app import cache
from app.db import connect


def seed() -> None:
    password = os.environ["DEMO_PASSWORD"]
    users = [
        ("alex@example.test", "Alex"),
        ("sam@example.test", "Sam"),
        ("taylor@example.test", "Taylor"),
        ("hima@example.test", "Hima"),
    ]
    with connect() as conn:
        for email, name in users:
            conn.execute(
                """
                INSERT INTO users (email, display_name, password_hash)
                VALUES (%s, %s, %s) ON CONFLICT (email) DO NOTHING
                """,
                (email, name, hash_password(password)),
            )
        ids = {
            row["email"]: row["id"]
            for row in conn.execute(
                "SELECT id, email FROM users WHERE email = ANY(%s)",
                ([email for email, _ in users],),
            ).fetchall()
        }
        start = datetime.now(timezone.utc) + timedelta(days=30)
        examples = [
            ("lamp", "alex@example.test", "ITEM", "SALE", "Desk lamp", "Working desk lamp.", 1, 1500, None, None),
            ("books", "alex@example.test", "ITEM", "SHARE", "Study books", "Borrow a study book.", 3, None, None, None),
            ("chair", "alex@example.test", "ITEM", "DONATE", "Dining chair", "Chair available for pickup.", 1, None, None, None),
            ("tutoring", "sam@example.test", "SERVICE", None, "Math tutoring", "One-hour tutoring slot.", 2, None, start, start + timedelta(hours=1)),
            ("moving", "sam@example.test", "SERVICE", None, "Moving help", "Help carrying boxes.", 1, None, start + timedelta(days=1), start + timedelta(days=1, hours=2)),
            ("badminton", "taylor@example.test", "ACTIVITY", None, "Badminton", "Community badminton game.", 4, None, start + timedelta(days=2), start + timedelta(days=2, hours=1)),
        ]
        for key, email, category, mode, title, description, capacity, price, begins, ends in examples:
            conn.execute(
                """
                INSERT INTO listings
                    (seed_key, owner_id, category, offer_mode, title, description,
                     capacity, price_cents, starts_at, ends_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (seed_key) DO NOTHING
                """,
                (key, ids[email], category, mode, title, description, capacity, price, begins, ends),
            )
        for key, area in (
            ("lamp", "Campus neighborhood"), ("books", "Campus neighborhood"),
            ("chair", "North Boulder"), ("tutoring", "Online"),
            ("moving", "Central Boulder"), ("badminton", "East Boulder"),
        ):
            conn.execute(
                "UPDATE listings SET location = %s WHERE seed_key = %s AND location IS NULL",
                (area, key),
            )
        listing_ids = {
            row["seed_key"]: row["id"]
            for row in conn.execute(
                "SELECT id, seed_key FROM listings WHERE seed_key = ANY(%s)",
                ([example[0] for example in examples],),
            ).fetchall()
        }
        for key, email in (("lamp", "sam@example.test"), ("badminton", "alex@example.test")):
            listing_id, user_id = listing_ids[key], ids[email]
            existing = conn.execute(
                "SELECT id FROM reservations WHERE listing_id = %s AND user_id = %s LIMIT 1",
                (listing_id, user_id),
            ).fetchone()
            if existing is None:
                reserved = conn.execute(
                    """UPDATE listings SET allocated_count = allocated_count + 1
                       WHERE id = %s AND allocated_count < capacity RETURNING id""",
                    (listing_id,),
                ).fetchone()
                if reserved is not None:
                    conn.execute(
                        """INSERT INTO reservations (listing_id, user_id, status)
                           VALUES (%s, %s, 'CONFIRMED')""",
                        (listing_id, user_id),
                    )
        lamp_id, taylor_id = listing_ids["lamp"], ids["taylor@example.test"]
        waiting = conn.execute(
            "SELECT id FROM waitlist_entries WHERE listing_id = %s AND user_id = %s LIMIT 1",
            (lamp_id, taylor_id),
        ).fetchone()
        if waiting is None:
            full = conn.execute(
                "SELECT allocated_count = capacity AS value FROM listings WHERE id = %s",
                (lamp_id,),
            ).fetchone()["value"]
            if full:
                conn.execute(
                    """INSERT INTO waitlist_entries (listing_id, user_id, status)
                       VALUES (%s, %s, 'WAITING')""",
                    (lamp_id, taylor_id),
                )
    cache.invalidate_collections()
    print("Ensured four demo users, six listings, two reservations, and one waitlist example.")


if __name__ == "__main__":
    seed()
