"""Add customer name/WhatsApp number to table_sessions and upi_id to restaurants.

Revision ID: 0018_session_customer_and_upi
Revises: 0017_saas_management
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_session_customer_and_upi"
down_revision: str | None = "0017_saas_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("table_sessions", sa.Column("customer_name", sa.String(120), nullable=True))
    op.add_column("table_sessions", sa.Column("customer_phone", sa.String(32), nullable=True))
    op.add_column("restaurants", sa.Column("upi_id", sa.String(120), nullable=True))


def downgrade() -> None:
    op.drop_column("restaurants", "upi_id")
    op.drop_column("table_sessions", "customer_phone")
    op.drop_column("table_sessions", "customer_name")
