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


def test_companion_migration_backfills_status_and_creates_tables(tmp_path: Path) -> None:
    database = tmp_path / "companion.db"
    run_alembic(database, "upgrade", "0009_preserve_task_audit_logs")

    user_id = "11111111-1111-1111-1111-111111111111"
    board_id = "22222222-2222-2222-2222-222222222222"
    column_ids = [
        "33333333-3333-3333-3333-333333333333",
        "44444444-4444-4444-4444-444444444444",
        "55555555-5555-5555-5555-555555555555",
        "66666666-6666-6666-6666-666666666666",
    ]
    task_id = "77777777-7777-7777-7777-777777777777"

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
        connection.executemany(
            """
            INSERT INTO board_columns (
                id, board_id, name, position, created_at, updated_at
            ) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            [
                (column_ids[0], board_id, "A Fazer", 0),
                (column_ids[1], board_id, "Em andamento", 1),
                (column_ids[2], board_id, "Code Review", 2),
                (column_ids[3], board_id, "Concluído", 3),
            ],
        )
        connection.execute(
            """
            INSERT INTO tasks (
                id, column_id, title, description, priority, due_date, position,
                created_at, updated_at
            ) VALUES (?, ?, 'Tarefa', NULL, 'medium', NULL, 0,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (task_id, column_ids[0]),
        )

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        statuses = {
            name: status
            for name, status in connection.execute(
                "SELECT name, status FROM board_columns ORDER BY position"
            )
        }
        task_columns = {row[1] for row in connection.execute("PRAGMA table_info(tasks)")}
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }

    assert statuses == {
        "Backlog": "backlog",
        "Em refinamento": "refinement",
        "A Fazer": "todo",
        "Em andamento": "in_progress",
        "Pronto pra testes": "ready_for_testing",
        "Em teste": "testing",
        "Concluído": "done",
    }
    assert "assignee_id" in task_columns
    assert {"work_sessions", "screenshots"} <= tables

    run_alembic(database, "downgrade", "0009_preserve_task_audit_logs")
    with sqlite3.connect(database) as connection:
        column_names = {row[1] for row in connection.execute("PRAGMA table_info(board_columns)")}
        task_columns = {row[1] for row in connection.execute("PRAGMA table_info(tasks)")}
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }

    assert "status" not in column_names
    assert "assignee_id" not in task_columns
    assert "work_sessions" not in tables
    assert "screenshots" not in tables

    run_alembic(database, "upgrade", "head")
