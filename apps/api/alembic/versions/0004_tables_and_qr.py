"""Phase 3: Dining tables, secure QR tokens, table sessions, and reservations anchor.

Revision ID: 0004_tables_and_qr
Revises: 0003_restaurant_branch_mgmt
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_tables_and_qr"
down_revision: str | None = "0003_restaurant_branch_mgmt"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "dining_tables",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "floor_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("floors.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("table_number", sa.String(24), nullable=False),
        sa.Column("label", sa.String(80), nullable=True),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("status", sa.String(24), nullable=False, server_default="AVAILABLE"),
        sa.Column("qr_token", sa.String(96), nullable=False),
        sa.Column("qr_rotated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "assigned_waiter_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "merged_into_table_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("dining_tables.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("branch_id", "table_number", name="uq_tables_branch_number"),
        sa.UniqueConstraint("qr_token", name="uq_dining_tables_qr_token"),
    )
    op.create_index("ix_dining_tables_restaurant_id", "dining_tables", ["restaurant_id"])
    op.create_index("ix_dining_tables_branch_id", "dining_tables", ["branch_id"])
    op.create_index("ix_dining_tables_floor_id", "dining_tables", ["floor_id"])
    op.create_index("ix_dining_tables_status", "dining_tables", ["status"])
    op.create_index("ix_dining_tables_qr_token", "dining_tables", ["qr_token"], unique=True)
    op.create_index("ix_dining_tables_assigned_waiter_id", "dining_tables", ["assigned_waiter_id"])
    op.create_index(
        "ix_dining_tables_merged_into_table_id",
        "dining_tables",
        ["merged_into_table_id"],
    )

    op.create_table(
        "table_sessions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "table_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("dining_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("session_token", sa.String(96), nullable=False),
        sa.Column("guest_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="ACTIVE"),
        sa.Column(
            "opened_by_user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("session_token", name="uq_table_sessions_session_token"),
    )
    op.create_index("ix_table_sessions_restaurant_id", "table_sessions", ["restaurant_id"])
    op.create_index("ix_table_sessions_branch_id", "table_sessions", ["branch_id"])
    op.create_index("ix_table_sessions_table_id", "table_sessions", ["table_id"])
    op.create_index(
        "ix_table_sessions_session_token", "table_sessions", ["session_token"], unique=True
    )
    op.create_index("ix_table_sessions_status", "table_sessions", ["status"])

    op.create_table(
        "table_reservations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("branches.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "table_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("dining_tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("guest_name", sa.String(120), nullable=False),
        sa.Column("guest_phone", sa.String(32), nullable=False),
        sa.Column("guest_count", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("reserved_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="CONFIRMED"),
        sa.Column("notes", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_table_reservations_restaurant_id", "table_reservations", ["restaurant_id"])
    op.create_index("ix_table_reservations_branch_id", "table_reservations", ["branch_id"])
    op.create_index("ix_table_reservations_table_id", "table_reservations", ["table_id"])
    op.create_index("ix_table_reservations_reserved_for", "table_reservations", ["reserved_for"])
    op.create_index("ix_table_reservations_status", "table_reservations", ["status"])


def downgrade() -> None:
    op.drop_table("table_reservations")
    op.drop_table("table_sessions")
    op.drop_table("dining_tables")
