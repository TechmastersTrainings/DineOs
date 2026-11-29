"""Shared table carts, session guests, cart events, order rounds, and session payments."""

from alembic import op
import sqlalchemy as sa

revision = "0007_shared_table_cart"
down_revision = "0006_advanced_features"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("table_sessions", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("round_number", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("orders", sa.Column("waiter_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.add_column("orders", sa.Column("customer_summary", sa.String(255), nullable=True))

    op.create_table(
        "table_session_guests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_session_id", sa.Uuid(), sa.ForeignKey("table_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_name", sa.String(120), nullable=False),
        sa.Column("guest_token", sa.String(128), nullable=False, unique=True),
        sa.Column("is_host", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "shared_carts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("branch_id", sa.Uuid(), sa.ForeignKey("branches.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_session_id", sa.Uuid(), sa.ForeignKey("table_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="ACTIVE"),
        sa.Column("reviewed_by_staff_id", sa.Uuid(), sa.ForeignKey("staff.id", ondelete="SET NULL"), nullable=True),
        sa.Column("submitted_order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "cart_items",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shared_cart_id", sa.Uuid(), sa.ForeignKey("shared_carts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("menu_item_id", sa.Uuid(), sa.ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("variant_id", sa.Uuid(), sa.ForeignKey("item_variants.id", ondelete="SET NULL"), nullable=True),
        sa.Column("item_name", sa.String(160), nullable=False),
        sa.Column("variant_name", sa.String(80), nullable=True),
        sa.Column("modifiers_json", sa.JSON(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("added_by_guest_id", sa.Uuid(), sa.ForeignKey("table_session_guests.id", ondelete="SET NULL"), nullable=True),
        sa.Column("added_by_name", sa.String(120), nullable=False, server_default="Guest"),
        sa.Column("special_instructions", sa.Text(), nullable=True),
        sa.Column("modified_by_waiter", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "cart_item_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shared_cart_id", sa.Uuid(), sa.ForeignKey("shared_carts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_type", sa.String(16), nullable=False),
        sa.Column("actor_name", sa.String(120), nullable=False),
        sa.Column("action", sa.String(32), nullable=False),
        sa.Column("payload_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "order_rounds",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_session_id", sa.Uuid(), sa.ForeignKey("table_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("submitted_by_waiter_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="SUBMITTED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("table_session_id", "round_number", name="uq_session_round_number"),
    )

    op.create_table(
        "table_session_payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("table_session_id", sa.Uuid(), sa.ForeignKey("table_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payment_id", sa.Uuid(), sa.ForeignKey("payments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("table_session_id", "payment_id", name="uq_session_payment"),
    )


def downgrade() -> None:
    op.drop_table("table_session_payments")
    op.drop_table("order_rounds")
    op.drop_table("cart_item_events")
    op.drop_table("cart_items")
    op.drop_table("shared_carts")
    op.drop_table("table_session_guests")
    op.drop_column("orders", "customer_summary")
    op.drop_column("orders", "waiter_id")
    op.drop_column("orders", "round_number")
    op.drop_column("table_sessions", "expires_at")
