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

    run_alembic(database, "downgrade", "0021_post_visibility")

    assert "completed_at" not in column_names(database, "tasks")
    assert "ix_tasks_assignee_completed" not in index_names(database, "tasks")
    assert "ix_work_sessions_user_ended" not in index_names(database, "work_sessions")
    assert "ix_user_badges_user_awarded" not in index_names(database, "user_badges")
