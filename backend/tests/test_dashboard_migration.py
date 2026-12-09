import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).parents[1]


def run_alembic(database: Path, *arguments: str) -> None:
    environment = {
        **os.environ,
        "DATABASE_URL": f"sqlite+aiosqlite:///{database}",
    }
    subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=BACKEND_ROOT,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )


def index_names(database: Path, table: str) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute(f"PRAGMA index_list({table})")}


def column_names(database: Path, table: str) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def test_dashboard_migration_adds_completion_column_and_indexes(tmp_path: Path) -> None:
    database = tmp_path / "dashboard.db"
    run_alembic(database, "upgrade", "0021_post_visibility")
    assert "completed_at" not in column_names(database, "tasks")

    run_alembic(database, "upgrade", "0022_dashboard_indicators")

    assert "completed_at" in column_names(database, "tasks")
    assert "ix_tasks_assignee_completed" in index_names(database, "tasks")
    assert "ix_work_sessions_user_ended" in index_names(database, "work_sessions")
    assert "ix_user_badges_user_awarded" in index_names(database, "user_badges")
    assert "ix_task_audit_logs_user_created" in index_names(database, "task_audit_logs")
    assert "ix_posts_user_created" in index_names(database, "posts")

    run_alembic(database, "downgrade", "0021_post_visibility")

    assert "completed_at" not in column_names(database, "tasks")
    assert "ix_tasks_assignee_completed" not in index_names(database, "tasks")
    assert "ix_work_sessions_user_ended" not in index_names(database, "work_sessions")
    assert "ix_user_badges_user_awarded" not in index_names(database, "user_badges")
    assert "ix_task_audit_logs_user_created" not in index_names(database, "task_audit_logs")
    assert "ix_posts_user_created" not in index_names(database, "posts")


def test_dashboard_migration_backfills_tasks_already_in_done_columns(tmp_path: Path) -> None:
    database = tmp_path / "dashboard-backfill.db"
    run_alembic(database, "upgrade", "0021_post_visibility")

    user_id = "11111111-1111-1111-1111-111111111111"
    board_id = "22222222-2222-2222-2222-222222222222"
    column_id = "33333333-3333-3333-3333-333333333333"
    task_id = "44444444-4444-4444-4444-444444444444"

    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'owner@example.com', 'hash', 1, 0, 1, 'Owner',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (user_id,),
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Produto', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (board_id, user_id),
        )
        connection.execute(
            """
            INSERT INTO board_columns (
                id, board_id, name, status, position, created_at, updated_at
            ) VALUES (?, ?, 'Concluído', 'done', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (column_id, board_id),
        )
        connection.execute(
            """
            INSERT INTO tasks (
                id, column_id, title, description, priority, due_date, position,
                created_at, updated_at
            ) VALUES (?, ?, 'Entregue', NULL, 'medium', NULL, 0,
                      CURRENT_TIMESTAMP, '2026-12-05 12:00:00')
            """,
            (task_id, column_id),
        )

    run_alembic(database, "upgrade", "0022_dashboard_indicators")

    with sqlite3.connect(database) as connection:
        completed_at = connection.execute(
            "SELECT completed_at FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()[0]

    assert completed_at is not None
