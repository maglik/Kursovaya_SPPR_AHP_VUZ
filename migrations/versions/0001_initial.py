"""Начальная схема БД: пользователи, справочник, задачи AHP, снимки, сценарии, журнал событий.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-20
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(64), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="applicant"),
        sa.Column("display_name", sa.String(128), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "applicant_profiles",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("education", sa.String(255), nullable=False, server_default=""),
        sa.Column("preferred_directions", sa.Text(), nullable=False, server_default=""),
        sa.Column("preferred_city", sa.String(128), nullable=False, server_default=""),
        sa.Column("budget_rub", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("study_form", sa.String(64), nullable=False, server_default="любая"),
        sa.Column("priority_criteria", sa.Text(), nullable=False, server_default=""),
    )

    op.create_table(
        "criteria",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("direction", sa.String(16), nullable=False, server_default="maximize"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_index("ix_criteria_code", "criteria", ["code"], unique=True)

    op.create_table(
        "universities",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(200), nullable=False, unique=True),
        sa.Column("city", sa.String(128), nullable=False, server_default=""),
        sa.Column("rating", sa.Float(), nullable=False, server_default="0"),
        sa.Column("website", sa.String(255), nullable=False, server_default=""),
    )

    op.create_table(
        "master_programs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "university_id",
            sa.Integer(),
            sa.ForeignKey("universities.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("direction", sa.String(200), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("curriculum", sa.Text(), nullable=False, server_default=""),
        sa.Column("requirements", sa.Text(), nullable=False, server_default=""),
        sa.Column("study_form", sa.String(64), nullable=False, server_default="очная"),
        sa.Column("duration_years", sa.Float(), nullable=False, server_default="2"),
        sa.Column("tuition_rub", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("city", sa.String(128), nullable=False, server_default=""),
        sa.Column("dormitory", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("teachers", sa.Text(), nullable=False, server_default=""),
        sa.Column("career", sa.Text(), nullable=False, server_default=""),
        sa.Column("url", sa.String(255), nullable=False, server_default=""),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("university_id", "title", name="uq_program_title"),
    )
    op.create_index("ix_master_programs_university_id", "master_programs", ["university_id"])

    op.create_table(
        "program_reviews",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "program_id",
            sa.Integer(),
            sa.ForeignKey("master_programs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("author", sa.String(128), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_program_reviews_program_id", "program_reviews", ["program_id"])

    op.create_table(
        "comparison_tasks",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("criteria_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("alternatives_json", sa.Text(), nullable=False, server_default="[]"),
        sa.Column("criteria_matrix_json", sa.Text(), nullable=True),
        sa.Column("alternative_matrices_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_comparison_tasks_owner_id", "comparison_tasks", ["owner_id"])

    op.create_table(
        "ranking_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "task_id",
            sa.String(64),
            sa.ForeignKey("comparison_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("method", sa.String(32), nullable=False, server_default="normalize"),
        sa.Column("result_json", sa.Text(), nullable=False),
        sa.Column("is_consistent", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ranking_snapshots_task_id", "ranking_snapshots", ["task_id"])

    op.create_table(
        "scenarios",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("task_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scenarios_user_id", "scenarios", ["user_id"])

    op.create_table(
        "event_log",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("event_type", sa.String(128), nullable=False),
        sa.Column("aggregate_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("delivered", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    for table in (
        "event_log",
        "scenarios",
        "ranking_snapshots",
        "comparison_tasks",
        "program_reviews",
        "master_programs",
        "universities",
        "criteria",
        "applicant_profiles",
        "users",
    ):
        op.drop_table(table)
