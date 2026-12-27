"""Phase 6: Kitchen Display System (KDS) prep timers, stations, and item-wise status.

Revision ID: 0007_kitchen_display_system
Revises: 0006_orders_and_realtime
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_kitchen_display_system"
down_revision: str | None = "0006_orders_and_realtime"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("prep_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "order_items",
        sa.Column("station", sa.String(24), nullable=False, server_default="HOT"),
    )
    op.add_column(
        "order_items",
        sa.Column("prep_status", sa.String(20), nullable=False, server_default="PENDING"),
    )
    op.create_index("ix_order_items_station", "order_items", ["station"])


def downgrade() -> None:
    op.drop_index("ix_order_items_station", table_name="order_items")
    op.drop_column("order_items", "prep_status")
    op.drop_column("order_items", "station")
    op.drop_column("orders", "ready_at")
    op.drop_column("orders", "prep_started_at")
