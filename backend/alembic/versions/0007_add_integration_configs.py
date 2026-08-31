"""Add project-owned integration configurations.

Revision ID: 0007_add_integration_configs
Revises: 0006_add_suite_fields
Create Date: 2026-08-31
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_add_integration_configs"
down_revision: str | None = "0006_add_suite_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "integration_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("integration_id", sa.String(80), nullable=False),
        sa.Column("action_id", sa.String(80), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("source", sa.String(30), nullable=False, server_default="manual"),
        sa.Column("content_format", sa.String(20), nullable=False, server_default="json"),
        sa.Column("template_path", sa.String(500), nullable=True),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_integration_configs_project_id", "integration_configs", ["project_id"])
    op.create_index(
        "ix_integration_configs_integration_id", "integration_configs", ["integration_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_integration_configs_integration_id", table_name="integration_configs")
    op.drop_index("ix_integration_configs_project_id", table_name="integration_configs")
    op.drop_table("integration_configs")
