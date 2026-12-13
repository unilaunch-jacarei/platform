import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).parents[1]

USER_ID = "11111111-1111-1111-1111-111111111111"
BOARD_ID = "22222222-2222-2222-2222-222222222222"
COLUMN_ID = "33333333-3333-3333-3333-333333333333"
TASK_ID = "44444444-4444-4444-4444-444444444444"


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


def insert_task(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'comentario@example.com', 'hash', 1, 0, 1, 'Pessoa Autora',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(USER_ID),),
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Quadro', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(BOARD_ID), sqlite_id(USER_ID)),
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
            ) VALUES (?, ?, 'Tarefa com conversa', NULL, NULL, 'medium',
                      NULL, 0, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(TASK_ID), sqlite_id(COLUMN_ID)),
        )


def test_migration_de_comentarios_de_tarefa_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "comentarios-de-tarefa.db"
    run_alembic(database, "upgrade", "0026_imagens_de_perfil")
    insert_task(database)

    assert columns(database, "task_comments") == {}

    run_alembic(database, "upgrade", "0027_comentarios_de_tarefa")

    comentarios = columns(database, "task_comments")
    assert comentarios["task_id"][3] == 1  # NOT NULL
    assert comentarios["author_id"][3] == 1
    assert comentarios["content"][3] == 1
    assert comentarios["parent_id"][3] == 0  # resposta de um nível
    assert comentarios["edited_at"][3] == 0

    assert index_names(database, "task_comments") >= {
        "ix_task_comments_author_id",
        "ix_task_comments_parent_id",
        "ix_task_comments_task_created",
    }

    assert foreign_keys(database, "task_comments") == {
        "task_id": ("tasks", "CASCADE"),
        "author_id": ("usuarios", "CASCADE"),
        "parent_id": ("task_comments", "CASCADE"),
    }

    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO task_comments (
                id, task_id, author_id, parent_id, content, edited_at, created_at, updated_at
            ) VALUES ('55555555555555555555555555555555', ?, ?, NULL,
                      '**negrito**\n\n- item', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(TASK_ID), sqlite_id(USER_ID)),
        )
        connection.execute(
            """
            INSERT INTO task_comments (
                id, task_id, author_id, parent_id, content, edited_at, created_at, updated_at
            ) VALUES ('66666666666666666666666666666666', ?, ?, ?,
                      'resposta', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(TASK_ID), sqlite_id(USER_ID), "55555555555555555555555555555555"),
        )
        guardados = connection.execute(
            "SELECT id, parent_id, content, edited_at FROM task_comments ORDER BY id"
        ).fetchall()

    assert guardados[0][1] is None
    assert guardados[0][2] == "**negrito**\n\n- item"
    assert guardados[0][3] is None
    assert guardados[1][1] == "55555555555555555555555555555555"
    assert guardados[1][3] is not None

    run_alembic(database, "downgrade", "0026_imagens_de_perfil")

    assert columns(database, "task_comments") == {}
    assert index_names(database, "task_comments") == set()
    with sqlite3.connect(database) as connection:
        tarefa = connection.execute("SELECT title FROM tasks WHERE id = ?", (sqlite_id(TASK_ID),))
        assert tarefa.fetchone() == ("Tarefa com conversa",)
