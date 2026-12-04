import os
from datetime import datetime, timedelta, timezone

from app.auth import hash_password
from app.db import connect


def seed() -> None:
    password = os.environ["DEMO_PASSWORD"]
    users = [
        ("alex@example.test", "Alex"),
        ("sam@example.test", "Sam"),
        ("taylor@example.test", "Taylor"),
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
    print("Seeded three demo users and six category examples (safe to rerun).")


if __name__ == "__main__":
    seed()
