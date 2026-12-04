import os

import psycopg
from psycopg.rows import dict_row


def connect() -> psycopg.Connection:
    # Alembic uses SQLAlchemy's driver name; psycopg accepts the plain scheme.
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)
    return psycopg.connect(url, row_factory=dict_row)
