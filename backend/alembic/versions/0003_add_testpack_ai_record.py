"""Add testpacks and ai_records tables.

Revision ID: 0003_add_testpack_ai_record
Revises: 0002_add_quality_code_scan
Create Date: 2026-06-14
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_add_testpack_ai_record"
down_revision: str | None = "0002_add_quality_code_scan"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "testpacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("version", sa.String(30), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("target_type", sa.String(80), nullable=False),
        sa.Column("source_path", sa.String(500), nullable=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_testpacks_name", "testpacks", ["name"])

    op.create_table(
        "ai_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("related_type", sa.String(80), nullable=True),
        sa.Column("related_id", sa.Integer(), nullable=True),
        sa.Column("task_type", sa.String(50), nullable=False),
        sa.Column("input_context", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("output_content", sa.Text(), nullable=True),
        sa.Column("parsed_output", sa.JSON(), nullable=True),
        sa.Column("review_status", sa.String(50), nullable=False, server_default="not_required"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ai_records_project_id", "ai_records", ["project_id"])


def downgrade() -> None:
    op.drop_table("ai_records")
    op.drop_table("testpacks")
