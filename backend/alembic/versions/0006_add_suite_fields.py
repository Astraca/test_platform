"""Add suite_type, status, stop_on_failure to test_suites and created_at to test_suite_cases.

Revision ID: 0006_add_suite_fields
Revises: 0005_add_previous_status
Create Date: 2026-06-15
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_add_suite_fields"
down_revision: str | None = "0005_add_previous_status"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "test_suites",
        sa.Column("suite_type", sa.String(50), nullable=False, server_default="custom"),
    )
    op.add_column(
        "test_suites",
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
    )
    op.add_column(
        "test_suites",
        sa.Column(
            "stop_on_failure", sa.Boolean(), nullable=False, server_default="1"
        ),
    )
    op.add_column(
        "test_suite_cases",
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("CURRENT_TIMESTAMP")),
    )


def downgrade() -> None:
    op.drop_column("test_suite_cases", "created_at")
    op.drop_column("test_suites", "stop_on_failure")
    op.drop_column("test_suites", "status")
    op.drop_column("test_suites", "suite_type")
