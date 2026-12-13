import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).parents[1]

AUTHOR_ID = "11111111-1111-1111-1111-111111111111"
MENTIONED_ID = "22222222-2222-2222-2222-222222222222"
BOARD_ID = "33333333-3333-3333-3333-333333333333"
COLUMN_ID = "44444444-4444-4444-4444-444444444444"
TASK_ID = "55555555-5555-5555-5555-555555555555"
COMMENT_ID = "66666666-6666-6666-6666-666666666666"
MENTION_ID = "77777777-7777-7777-7777-777777777777"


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


def sqlite_id(value: str) -> str:
    return value.replace("-", "")


def columns(database: Path, table: str) -> dict[str, tuple]:
    with sqlite3.connect(database) as connection:
        return {row[1]: row for row in connection.execute(f"PRAGMA table_info({table})")}


def index_names(database: Path, table: str) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute(f"PRAGMA index_list({table})")}


def foreign_keys(database: Path, table: str) -> dict[str, tuple[str, str]]:
    with sqlite3.connect(database) as connection:
        rows = connection.execute(f"PRAGMA foreign_key_list({table})").fetchall()
    return {row[3]: (row[2], row[6]) for row in rows}


def insert_conversation(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        for user_id, email, nome in (
            (AUTHOR_ID, "autora@example.com", "Pessoa Autora"),
            (MENTIONED_ID, "mencionada@example.com", "Pessoa Mencionada"),
        ):
            connection.execute(
                """
                INSERT INTO usuarios (
                    id, email, hashed_password, is_active, is_superuser, is_verified,
                    nome, created_at, updated_at
                ) VALUES (?, ?, 'hash', 1, 0, 1, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (sqlite_id(user_id), email, nome),
            )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Quadro', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(BOARD_ID), sqlite_id(AUTHOR_ID)),
        )
        connection.execute(
            """
            INSERT INTO board_columns (
                id, board_id, name, status, position, created_at, updated_at
            ) VALUES (?, ?, 'A Fazer', 'backlog', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(COLUMN_ID), sqlite_id(BOARD_ID)),
        )
        connection.execute(
            """
            INSERT INTO tasks (
                id, column_id, title, description, assignee_id, priority,
                due_date, position, completed_at, created_at, updated_at
            ) VALUES (?, ?, 'Tarefa com menção', NULL, NULL, 'medium',
                      NULL, 0, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(TASK_ID), sqlite_id(COLUMN_ID)),
        )
        connection.execute(
            """
            INSERT INTO task_comments (
                id, task_id, author_id, parent_id, content, edited_at, created_at, updated_at
            ) VALUES (?, ?, ?, NULL, 'Oi @Pessoa Mencionada', NULL,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(COMMENT_ID), sqlite_id(TASK_ID), sqlite_id(AUTHOR_ID)),
        )


def test_migration_de_mencoes_de_tarefa_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "mencoes-de-tarefa.db"
    run_alembic(database, "upgrade", "0027_comentarios_de_tarefa")
    insert_conversation(database)

    assert columns(database, "task_comment_mentions") == {}

    run_alembic(database, "upgrade", "0028_mencoes_de_tarefa")

    mencoes = columns(database, "task_comment_mentions")
    assert mencoes["comment_id"][3] == 1  # NOT NULL
    assert mencoes["user_id"][3] == 1
    assert mencoes["created_at"][3] == 1

    assert index_names(database, "task_comment_mentions") >= {
        "ix_task_comment_mentions_comment_id",
        "ix_task_comment_mentions_user_id",
    }

    assert foreign_keys(database, "task_comment_mentions") == {
        "comment_id": ("task_comments", "CASCADE"),
        "user_id": ("usuarios", "CASCADE"),
    }

    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO task_comment_mentions (id, comment_id, user_id, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(MENTION_ID), sqlite_id(COMMENT_ID), sqlite_id(MENTIONED_ID)),
        )
        guardadas = connection.execute(
            "SELECT comment_id, user_id FROM task_comment_mentions"
        ).fetchall()

    assert guardadas == [(sqlite_id(COMMENT_ID), sqlite_id(MENTIONED_ID))]

    run_alembic(database, "downgrade", "0027_comentarios_de_tarefa")

    assert columns(database, "task_comment_mentions") == {}
    assert index_names(database, "task_comment_mentions") == set()
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM task_comments").fetchone() == (1,)
        assert connection.execute("SELECT COUNT(*) FROM tasks").fetchone() == (1,)
