import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).parents[1]
REVISAO_ANTERIOR = "0029_notificacoes_de_tarefa"
REVISAO_ORIGEM = "0030_origem_do_comentario"

USER_ID = "11111111-1111-1111-1111-111111111111"
BOARD_ID = "22222222-2222-2222-2222-222222222222"
COLUMN_ID = "33333333-3333-3333-3333-333333333333"
TASK_ID = "44444444-4444-4444-4444-444444444444"
COMMENT_ID = "55555555-5555-5555-5555-555555555555"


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


def insert_comment(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'origem@example.com', 'hash', 1, 0, 1, 'Pessoa Autora',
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
        connection.execute(
            """
            INSERT INTO task_comments (
                id, task_id, author_id, parent_id, content, edited_at, created_at, updated_at
            ) VALUES (?, ?, ?, NULL, 'Comentário anterior', NULL,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(COMMENT_ID), sqlite_id(TASK_ID), sqlite_id(USER_ID)),
        )


def test_migration_da_origem_do_comentario_de_tarefa_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "origem-do-comentario.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    insert_comment(database)

    assert "source" not in columns(database, "task_comments")

    run_alembic(database, "upgrade", REVISAO_ORIGEM)

    comentarios = columns(database, "task_comments")
    assert comentarios["source"][3] == 0  # nullable: comentário humano não tem origem
    with sqlite3.connect(database) as connection:
        anterior = connection.execute(
            "SELECT content, source FROM task_comments WHERE id = ?", (sqlite_id(COMMENT_ID),)
        ).fetchone()
        assert anterior == ("Comentário anterior", None)
        connection.execute(
            "UPDATE task_comments SET source = 'OpenCode' WHERE id = ?", (sqlite_id(COMMENT_ID),)
        )
        com_origem = connection.execute(
            "SELECT source FROM task_comments WHERE id = ?", (sqlite_id(COMMENT_ID),)
        ).fetchone()

    assert com_origem == ("OpenCode",)

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    assert "source" not in columns(database, "task_comments")
    with sqlite3.connect(database) as connection:
        comentario = connection.execute(
            "SELECT content FROM task_comments WHERE id = ?", (sqlite_id(COMMENT_ID),)
        ).fetchone()

    assert comentario == ("Comentário anterior",)
