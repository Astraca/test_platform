"""Add runtime config files and project AI provider settings.

Revision ID: 0009_add_runtime_and_ai_provider_configs
Revises: 0008_add_environment_variables_and_template_versions
Create Date: 2026-08-31
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009_add_runtime_and_ai_provider_configs"
down_revision: str | None = "0008_add_environment_variables_and_template_versions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "integration_runtime_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("integration_id", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("config_format", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_integration_runtime_configs_project_id", "integration_runtime_configs", ["project_id"]
    )
    op.create_index(
        "ix_integration_runtime_configs_integration_id",
        "integration_runtime_configs",
        ["integration_id"],
    )
    op.create_table(
        "ai_provider_configs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("endpoint_url", sa.String(length=500), nullable=True),
        sa.Column("model_identifier", sa.String(length=200), nullable=True),
        sa.Column("credential_ref", sa.String(length=500), nullable=True),
        sa.Column("temperature_milli", sa.Integer(), nullable=False),
        sa.Column("system_prompt", sa.Text(), nullable=True),
        sa.Column("prompt_templates", sa.JSON(), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_provider_configs_project_id", "ai_provider_configs", ["project_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_provider_configs_project_id", table_name="ai_provider_configs")
    op.drop_table("ai_provider_configs")
    op.drop_index(
        "ix_integration_runtime_configs_integration_id", table_name="integration_runtime_configs"
    )
    op.drop_index(
        "ix_integration_runtime_configs_project_id", table_name="integration_runtime_configs"
    )
    op.drop_table("integration_runtime_configs")
