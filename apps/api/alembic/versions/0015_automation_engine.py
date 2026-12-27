"""Phase 16: Event-driven automation rules and idempotent execution history.

Revision ID: 0015_automation_engine
Revises: 0014_reservations_expanded
Create Date: 2026-12-25
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015_automation_engine"
down_revision: str | None = "0014_reservations_expanded"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "automation_rules",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("trigger_event", sa.String(64), nullable=False),
        sa.Column("condition_json", sa.Text(), nullable=True),
        sa.Column("action_type", sa.String(64), nullable=False),
        sa.Column("action_config_json", sa.Text(), nullable=True),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("requires_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_automation_rules_restaurant_id", "automation_rules", ["restaurant_id"])
    op.create_index("ix_automation_rules_trigger_event", "automation_rules", ["trigger_event"])
    op.create_index("ix_automation_rules_is_active", "automation_rules", ["is_active"])

    op.create_table(
        "automation_executions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("restaurants.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "rule_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("automation_rules.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trigger_event", sa.String(64), nullable=False),
        sa.Column("idempotency_key", sa.String(96), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("rule_id", "idempotency_key", name="uq_auto_exec_rule_idem"),
    )
    op.create_index(
        "ix_automation_executions_restaurant_id",
        "automation_executions",
        ["restaurant_id"],
    )
    op.create_index("ix_automation_executions_rule_id", "automation_executions", ["rule_id"])
    op.create_index("ix_automation_executions_status", "automation_executions", ["status"])


def downgrade() -> None:
    op.drop_table("automation_executions")
    op.drop_table("automation_rules")
