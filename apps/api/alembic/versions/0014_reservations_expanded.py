"""Phase 14: Reservation confirmation codes, deposits, and waitlist flag.

Revision ID: 0014_reservations_expanded
Revises: 0013_customer_crm_and_loyalty
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_reservations_expanded"
down_revision: str | None = "0013_customer_crm_and_loyalty"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "table_reservations",
        sa.Column("confirmation_code", sa.String(24), nullable=True),
    )
    op.add_column(
        "table_reservations",
        sa.Column("deposit_amount", sa.Numeric(12, 2), nullable=False, server_default="0.00"),
    )
    op.add_column(
        "table_reservations",
        sa.Column("is_waitlist", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_table_reservations_confirmation_code",
        "table_reservations",
        ["confirmation_code"],
    )


def downgrade() -> None:
    op.drop_index("ix_table_reservations_confirmation_code", table_name="table_reservations")
    op.drop_column("table_reservations", "is_waitlist")
    op.drop_column("table_reservations", "deposit_amount")
    op.drop_column("table_reservations", "confirmation_code")
