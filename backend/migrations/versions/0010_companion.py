"""platform companion: assignee, column status, work sessions and screenshots

Revision ID: 0010_companion
Revises: 0009_preserve_task_audit_logs
Create Date: 2026-11-30 18:30:00.000000

A coluna ``status`` dá semântica às colunas do Kanban, independente do nome, e
``assignee_id`` vincula a tarefa ao desenvolvedor. As tabelas de sessões e
capturas sustentam o companion e o painel do cliente.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0010_companion"
down_revision: str | Sequence[str] | None = "0009_preserve_task_audit_logs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    # --- Board columns: semântica de andamento ---
    if _is_sqlite():
        with op.batch_alter_table("board_columns") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "status",
                    sa.String(length=20),
                    nullable=False,
                    server_default="backlog",
                )
            )
            batch_op.create_check_constraint(
                "ck_board_columns_status",
                "status IN ('backlog', 'in_progress', 'review', 'done')",
            )
    else:
        op.add_column(
            "board_columns",
            sa.Column(
                "status",
                sa.String(length=20),
                nullable=False,
                server_default="backlog",
            ),
        )
        op.create_check_constraint(
            "ck_board_columns_status",
            "board_columns",
            "status IN ('backlog', 'in_progress', 'review', 'done')",
        )

    op.execute(
        "UPDATE board_columns SET status = 'done' "
        "WHERE lower(name) LIKE '%conclu%' OR lower(name) LIKE '%finaliz%' "
        "OR lower(name) LIKE '%done%'"
    )
    op.execute(
        "UPDATE board_columns SET status = 'review' "
        "WHERE lower(name) LIKE '%review%' OR lower(name) LIKE '%revis%'"
    )
    op.execute(
        "UPDATE board_columns SET status = 'in_progress' "
        "WHERE lower(name) LIKE '%andamento%' OR lower(name) LIKE '%progress%' "
        "OR lower(name) LIKE '%doing%'"
    )

    # --- Tasks: responsável ---
    if _is_sqlite():
        with op.batch_alter_table("tasks") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "assignee_id",
                    fastapi_users_db_sqlalchemy.generics.GUID(),
                    nullable=True,
                )
            )
            batch_op.create_index(op.f("ix_tasks_assignee_id"), ["assignee_id"], unique=False)
            batch_op.create_foreign_key(
                "fk_tasks_assignee_id_usuarios",
                "usuarios",
                ["assignee_id"],
                ["id"],
                ondelete="SET NULL",
            )
    else:
        op.add_column(
            "tasks",
            sa.Column(
                "assignee_id",
                fastapi_users_db_sqlalchemy.generics.GUID(),
                nullable=True,
            ),
        )
        op.create_index(op.f("ix_tasks_assignee_id"), "tasks", ["assignee_id"], unique=False)
        op.create_foreign_key(
            "fk_tasks_assignee_id_usuarios",
            "tasks",
            "usuarios",
            ["assignee_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # --- Sessões de trabalho ---
    op.create_table(
        "work_sessions",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("task_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("task_title", sa.String(length=255), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_work_sessions_board_id"), "work_sessions", ["board_id"])
    op.create_index(op.f("ix_work_sessions_task_id"), "work_sessions", ["task_id"])
    op.create_index(op.f("ix_work_sessions_user_id"), "work_sessions", ["user_id"])
    op.create_index(op.f("ix_work_sessions_started_at"), "work_sessions", ["started_at"])
    op.create_index(
        "uq_work_sessions_active_user",
        "work_sessions",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
        sqlite_where=sa.text("ended_at IS NULL"),
    )

    # --- Capturas de tela ---
    op.create_table(
        "screenshots",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "work_session_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=False,
        ),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("task_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "client_capture_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=False,
        ),
        sa.Column("task_title", sa.String(length=255), nullable=True),
        sa.Column("storage_key", sa.String(length=64), nullable=False),
        sa.Column("content_type", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("monitor_label", sa.String(length=100), nullable=True),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["work_session_id"], ["work_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("client_capture_id", name="uq_screenshots_client_capture_id"),
        sa.UniqueConstraint("storage_key"),
    )
    op.create_index(op.f("ix_screenshots_board_id"), "screenshots", ["board_id"])
    op.create_index(op.f("ix_screenshots_task_id"), "screenshots", ["task_id"])
    op.create_index(op.f("ix_screenshots_user_id"), "screenshots", ["user_id"])
    op.create_index(op.f("ix_screenshots_work_session_id"), "screenshots", ["work_session_id"])
    op.create_index(op.f("ix_screenshots_captured_at"), "screenshots", ["captured_at"])
    op.create_index("ix_screenshots_board_captured", "screenshots", ["board_id", "captured_at"])


def downgrade() -> None:
    op.drop_index("ix_screenshots_board_captured", table_name="screenshots")
    op.drop_index(op.f("ix_screenshots_captured_at"), table_name="screenshots")
    op.drop_index(op.f("ix_screenshots_work_session_id"), table_name="screenshots")
    op.drop_index(op.f("ix_screenshots_user_id"), table_name="screenshots")
    op.drop_index(op.f("ix_screenshots_task_id"), table_name="screenshots")
    op.drop_index(op.f("ix_screenshots_board_id"), table_name="screenshots")
    op.drop_table("screenshots")

    op.drop_index("uq_work_sessions_active_user", table_name="work_sessions")
    op.drop_index(op.f("ix_work_sessions_started_at"), table_name="work_sessions")
    op.drop_index(op.f("ix_work_sessions_user_id"), table_name="work_sessions")
    op.drop_index(op.f("ix_work_sessions_task_id"), table_name="work_sessions")
    op.drop_index(op.f("ix_work_sessions_board_id"), table_name="work_sessions")
    op.drop_table("work_sessions")

    if _is_sqlite():
        with op.batch_alter_table("tasks") as batch_op:
            batch_op.drop_constraint("fk_tasks_assignee_id_usuarios", type_="foreignkey")
            batch_op.drop_index(op.f("ix_tasks_assignee_id"))
            batch_op.drop_column("assignee_id")
    else:
        op.drop_constraint("fk_tasks_assignee_id_usuarios", "tasks", type_="foreignkey")
        op.drop_index(op.f("ix_tasks_assignee_id"), table_name="tasks")
        op.drop_column("tasks", "assignee_id")

    if _is_sqlite():
        with op.batch_alter_table("board_columns") as batch_op:
            batch_op.drop_constraint("ck_board_columns_status", type_="check")
            batch_op.drop_column("status")
    else:
        op.drop_constraint("ck_board_columns_status", "board_columns", type_="check")
        op.drop_column("board_columns", "status")
