"""Waiter table locking, transfer tracking, and targeted service requests."""

from alembic import op
import sqlalchemy as sa

revision = "0010_waiter_table_lock_transfer"
down_revision = "0009_guest_whatsapp"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dining_tables",
        sa.Column("assigned_waiter_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column("dining_tables", sa.Column("previous_waiter_name", sa.String(160), nullable=True))
    op.add_column(
        "service_requests",
        sa.Column("assigned_waiter_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("service_requests", "assigned_waiter_id")
    op.drop_column("dining_tables", "previous_waiter_name")
    op.drop_column("dining_tables", "assigned_waiter_id")
