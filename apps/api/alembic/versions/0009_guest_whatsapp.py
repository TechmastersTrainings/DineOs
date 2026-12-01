"""Add whatsapp_number to table_session_guests."""

from alembic import op
import sqlalchemy as sa

revision = "0009_guest_whatsapp"
down_revision = "0008_enterprise_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("table_session_guests", sa.Column("whatsapp_number", sa.String(32), nullable=True))


def downgrade() -> None:
    op.drop_column("table_session_guests", "whatsapp_number")
