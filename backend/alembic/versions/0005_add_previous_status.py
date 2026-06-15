"""Add previous_status column to test_cases.

Revision ID: 0005_add_previous_status
Revises: 0004_add_fixture_report
Create Date: 2026-06-15
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_add_previous_status"
down_revision: str | None = "0004_add_fixture_report"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "test_cases",
        sa.Column("previous_status", sa.String(50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("test_cases", "previous_status")
