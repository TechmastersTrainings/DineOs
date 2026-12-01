"""Enterprise restaurant IDs, staff codes, activity timeline, incidents, and support."""

from alembic import op
import sqlalchemy as sa

revision = "0008_enterprise_governance"
down_revision = "0007_shared_table_cart"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("restaurants", sa.Column("restaurant_code", sa.String(32), nullable=True))
    op.create_index("ix_restaurants_restaurant_code", "restaurants", ["restaurant_code"], unique=True)

    op.add_column("staff", sa.Column("staff_code", sa.String(32), nullable=True))
    op.add_column("staff", sa.Column("created_by_user_id", sa.Uuid(), nullable=True))
    op.add_column("staff", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("staff", sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_staff_staff_code", "staff", ["staff_code"], unique=False)

    op.create_table(
        "restaurant_sequences",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("seq_key", sa.String(120), nullable=False, unique=True),
        sa.Column("last_value", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "account_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("staff_id", sa.Uuid(), sa.ForeignKey("staff.id", ondelete="SET NULL"), nullable=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "restaurant_activity_logs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_code", sa.String(32), nullable=False, unique=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("severity", sa.String(24), nullable=False, server_default="INFO"),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("actor_account_ref", sa.String(64), nullable=True),
        sa.Column("related_ref", sa.String(120), nullable=True),
        sa.Column("resolution_status", sa.String(32), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "system_incidents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_code", sa.String(32), nullable=False, unique=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("affected_module", sa.String(64), nullable=False),
        sa.Column("affected_user_id", sa.Uuid(), nullable=True),
        sa.Column("error_category", sa.String(64), nullable=False),
        sa.Column("fingerprint", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(24), nullable=False, server_default="HIGH"),
        sa.Column("status", sa.String(32), nullable=False, server_default="DETECTED"),
        sa.Column("frequency", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("diagnostic_ref", sa.String(120), nullable=True),
        sa.Column("assigned_to", sa.String(160), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "incident_occurrences",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("system_incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("restaurant_id", sa.Uuid(), nullable=True),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("request_path", sa.String(255), nullable=True),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "incident_comments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("system_incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", sa.Uuid(), nullable=True),
        sa.Column("author_name", sa.String(160), nullable=False),
        sa.Column("is_internal", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "support_tickets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ticket_code", sa.String(32), nullable=False, unique=True),
        sa.Column("restaurant_id", sa.Uuid(), sa.ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("subject", sa.String(200), nullable=False),
        sa.Column("category", sa.String(48), nullable=False, server_default="TECHNICAL"),
        sa.Column("priority", sa.String(24), nullable=False, server_default="MEDIUM"),
        sa.Column("status", sa.String(32), nullable=False, server_default="OPEN"),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("system_incidents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "support_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ticket_id", sa.Uuid(), sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_user_id", sa.Uuid(), nullable=True),
        sa.Column("sender_name", sa.String(160), nullable=False),
        sa.Column("sender_role", sa.String(32), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "system_health_checks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("service_name", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("system_health_checks")
    op.drop_table("support_messages")
    op.drop_table("support_tickets")
    op.drop_table("incident_comments")
    op.drop_table("incident_occurrences")
    op.drop_table("system_incidents")
    op.drop_table("restaurant_activity_logs")
    op.drop_table("account_history")
    op.drop_table("restaurant_sequences")
    op.drop_index("ix_staff_staff_code", table_name="staff")
    op.drop_column("staff", "last_active_at")
    op.drop_column("staff", "last_login_at")
    op.drop_column("staff", "created_by_user_id")
    op.drop_column("staff", "staff_code")
    op.drop_index("ix_restaurants_restaurant_code", table_name="restaurants")
    op.drop_column("restaurants", "restaurant_code")
