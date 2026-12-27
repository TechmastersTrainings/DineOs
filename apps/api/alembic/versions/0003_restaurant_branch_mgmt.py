"""Phase 2: Restaurant profile, GST, taxes, service charge, hours, holidays, and floors.

Revision ID: 0003_restaurant_branch_mgmt
Revises: 0002_auth_and_access_control
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_restaurant_branch_mgmt"
down_revision: str | None = "0002_auth_and_access_control"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Extend restaurants table
    op.add_column("restaurants", sa.Column("legal_name", sa.String(200), nullable=True))
    op.add_column("restaurants", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("restaurants", sa.Column("cuisine_type", sa.String(100), nullable=True))
    op.add_column("restaurants", sa.Column("website", sa.String(255), nullable=True))

    op.add_column("restaurants", sa.Column("contact_email", sa.String(255), nullable=True))
    op.add_column("restaurants", sa.Column("contact_phone", sa.String(32), nullable=True))
    op.add_column("restaurants", sa.Column("address_line1", sa.String(255), nullable=True))
    op.add_column("restaurants", sa.Column("address_line2", sa.String(255), nullable=True))
    op.add_column("restaurants", sa.Column("city", sa.String(100), nullable=True))
    op.add_column("restaurants", sa.Column("state", sa.String(100), nullable=True))
    op.add_column("restaurants", sa.Column("postal_code", sa.String(20), nullable=True))
    op.add_column(
        "restaurants",
        sa.Column("country", sa.String(100), nullable=False, server_default="India"),
    )

    op.add_column(
        "restaurants",
        sa.Column("gst_registered", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("restaurants", sa.Column("gstin", sa.String(15), nullable=True))
    op.add_column("restaurants", sa.Column("gst_state_code", sa.String(2), nullable=True))

    op.add_column(
        "restaurants",
        sa.Column("currency_code", sa.String(3), nullable=False, server_default="INR"),
    )
    op.add_column(
        "restaurants",
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"),
    )

    op.add_column(
        "restaurants",
        sa.Column(
            "service_charge_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "restaurants",
        sa.Column(
            "service_charge_percent",
            sa.Numeric(5, 2),
            nullable=False,
            server_default="0.00",
        ),
    )
    op.add_column(
        "restaurants",
        sa.Column(
            "service_charge_taxable",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )

    op.add_column(
        "restaurants",
        sa.Column("cgst_percent", sa.Numeric(5, 2), nullable=False, server_default="2.50"),
    )
    op.add_column(
        "restaurants",
        sa.Column("sgst_percent", sa.Numeric(5, 2), nullable=False, server_default="2.50"),
    )
    op.add_column(
        "restaurants",
        sa.Column("igst_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
    )
    op.add_column(
        "restaurants",
        sa.Column(
            "prices_include_tax",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "restaurants",
        sa.Column(
            "accepts_qr_ordering",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "restaurants",
        sa.Column("accepts_takeaway", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "restaurants",
        sa.Column("accepts_delivery", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "restaurants",
        sa.Column(
            "auto_accept_orders",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "restaurants",
        sa.Column("order_number_prefix", sa.String(12), nullable=False, server_default="ORD"),
    )

    # Extend branches table
    op.add_column("branches", sa.Column("phone", sa.String(32), nullable=True))
    op.add_column("branches", sa.Column("email", sa.String(255), nullable=True))
    op.add_column("branches", sa.Column("address_line1", sa.String(255), nullable=True))
    op.add_column("branches", sa.Column("address_line2", sa.String(255), nullable=True))
    op.add_column("branches", sa.Column("city", sa.String(100), nullable=True))
    op.add_column("branches", sa.Column("state", sa.String(100), nullable=True))
    op.add_column("branches", sa.Column("postal_code", sa.String(20), nullable=True))
    op.add_column("branches", sa.Column("timezone_override", sa.String(64), nullable=True))
    op.add_column("branches", sa.Column("currency_override", sa.String(3), nullable=True))
    op.add_column(
        "branches",
        sa.Column("seating_capacity", sa.Integer(), nullable=False, server_default="0"),
    )

    # Branch business hours
    op.create_table(
        "branch_business_hours",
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
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("open_time", sa.Time(), nullable=True),
        sa.Column("close_time", sa.Time(), nullable=True),
        sa.Column("is_closed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("branch_id", "day_of_week", name="uq_branch_hours_day"),
        sa.CheckConstraint(
            "day_of_week >= 0 AND day_of_week <= 6",
            name="ck_branch_business_hours_day_of_week_range",
        ),
    )
    op.create_index(
        "ix_branch_business_hours_restaurant_id",
        "branch_business_hours",
        ["restaurant_id"],
    )
    op.create_index(
        "ix_branch_business_hours_branch_id",
        "branch_business_hours",
        ["branch_id"],
    )

    # Branch holidays
    op.create_table(
        "branch_holidays",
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
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("is_closed", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("open_time", sa.Time(), nullable=True),
        sa.Column("close_time", sa.Time(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("branch_id", "holiday_date", name="uq_branch_holiday_date"),
    )
    op.create_index("ix_branch_holidays_restaurant_id", "branch_holidays", ["restaurant_id"])
    op.create_index("ix_branch_holidays_branch_id", "branch_holidays", ["branch_id"])

    # Floors
    op.create_table(
        "floors",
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
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("floor_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seating_capacity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("branch_id", "name", name="uq_floors_branch_name"),
    )
    op.create_index("ix_floors_restaurant_id", "floors", ["restaurant_id"])
    op.create_index("ix_floors_branch_id", "floors", ["branch_id"])


def downgrade() -> None:
    op.drop_table("floors")
    op.drop_table("branch_holidays")
    op.drop_table("branch_business_hours")

    for col in (
        "seating_capacity",
        "currency_override",
        "timezone_override",
        "postal_code",
        "state",
        "city",
        "address_line2",
        "address_line1",
        "email",
        "phone",
    ):
        op.drop_column("branches", col)

    for col in (
        "order_number_prefix",
        "auto_accept_orders",
        "accepts_delivery",
        "accepts_takeaway",
        "accepts_qr_ordering",
        "prices_include_tax",
        "igst_percent",
        "sgst_percent",
        "cgst_percent",
        "service_charge_taxable",
        "service_charge_percent",
        "service_charge_enabled",
        "timezone",
        "currency_code",
        "gst_state_code",
        "gstin",
        "gst_registered",
        "country",
        "postal_code",
        "state",
        "city",
        "address_line2",
        "address_line1",
        "contact_phone",
        "contact_email",
        "website",
        "cuisine_type",
        "description",
        "legal_name",
    ):
        op.drop_column("restaurants", col)
