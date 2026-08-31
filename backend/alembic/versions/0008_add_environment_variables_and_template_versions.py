"""Add environment variables and versioned table-template metadata.

Revision ID: 0008_add_environment_variables_and_template_versions
Revises: 0007_add_integration_configs
Create Date: 2026-08-31
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008_add_environment_variables_and_template_versions"
down_revision: str | None = "0007_add_integration_configs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "environments",
        sa.Column("variables", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.add_column(
        "integration_configs",
        sa.Column("template_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "integration_configs",
        sa.Column("review_status", sa.String(length=30), nullable=False, server_default="approved"),
    )
    op.add_column(
        "integration_configs",
        sa.Column("csv_columns", sa.JSON(), nullable=False, server_default="[]"),
    )


def downgrade() -> None:
    op.drop_column("integration_configs", "csv_columns")
    op.drop_column("integration_configs", "review_status")
    op.drop_column("integration_configs", "template_version")
    op.drop_column("environments", "variables")
