"""Phase 5: Order priority, waiter assignment, partial serve, and immutable status history.

Revision ID: 0006_orders_and_realtime
Revises: 0005_menu_and_qr_ordering
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_orders_and_realtime"
down_revision: str | None = "0005_menu_and_qr_ordering"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("source", sa.String(16), nullable=False, server_default="QR"),
    )
    op.add_column(
        "orders",
        sa.Column("priority", sa.String(16), nullable=False, server_default="NORMAL"),
    )
    op.add_column(
        "orders",
        sa.Column(
            "assigned_waiter_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.add_column(
        "orders",
        sa.Column("cancellation_reason", sa.String(255), nullable=True),
    )
    op.create_index("ix_orders_priority", "orders", ["priority"])
    op.create_index("ix_orders_assigned_waiter_id", "orders", ["assigned_waiter_id"])

    op.add_column(
        "order_items",
        sa.Column("served_quantity", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "order_status_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("from_status", sa.String(20), nullable=True),
        sa.Column("to_status", sa.String(20), nullable=False),
        sa.Column(
            "changed_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_order_status_history_order_id", "order_status_history", ["order_id"])
    op.create_index("ix_order_status_history_created_at", "order_status_history", ["created_at"])


def downgrade() -> None:
    op.drop_table("order_status_history")
    op.drop_column("order_items", "served_quantity")
    op.drop_index("ix_orders_assigned_waiter_id", table_name="orders")
    op.drop_index("ix_orders_priority", table_name="orders")
    op.drop_column("orders", "cancellation_reason")
    op.drop_column("orders", "assigned_waiter_id")
    op.drop_column("orders", "priority")
    op.drop_column("orders", "source")
