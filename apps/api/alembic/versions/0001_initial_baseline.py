"""Initial baseline migration for DineOS Phase 0.

Revision ID: 0001_initial_baseline
Revises:
Create Date: 2026-12-24
"""

from collections.abc import Sequence

revision: str = "0001_initial_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Phase 0 establishes the migration pipeline without premature domain tables."""
    pass


def downgrade() -> None:
    """No-op rollback for baseline revision."""
    pass
