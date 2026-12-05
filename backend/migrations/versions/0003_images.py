"""Optional GCS image metadata for listings."""

from alembic import op

revision = "0003_images"
down_revision = "0002_async"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE listings ADD COLUMN image_object_name TEXT")
    op.execute("ALTER TABLE listings ADD COLUMN image_content_type TEXT")


def downgrade() -> None:
    op.execute("ALTER TABLE listings DROP COLUMN image_content_type")
    op.execute("ALTER TABLE listings DROP COLUMN image_object_name")
