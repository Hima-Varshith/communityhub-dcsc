"""Optional public area for listing pickup or meeting."""

from alembic import op

revision = "0004_location"
down_revision = "0003_images"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN location TEXT CHECK (location IS NULL OR length(trim(location)) BETWEEN 1 AND 120)")


def downgrade() -> None:
    op.execute("ALTER TABLE listings DROP COLUMN location")
