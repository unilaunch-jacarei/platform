import sqlite3
from pathlib import Path

from migration_helpers import run_alembic, sqlite_id

REVISAO_ANTERIOR = "0031_fluxo_de_colunas"
REVISAO_MOVIMENTACAO = "0032_ultima_movimentacao"

USER_ID = "11111111-1111-1111-1111-111111111111"
BOARD_ID = "22222222-2222-2222-2222-222222222222"
COLUMN_ID = "33333333-3333-3333-3333-333333333333"
TASK_ID = "44444444-4444-4444-4444-444444444444"


def columns(database: Path, table: str) -> dict[str, tuple]:
    with sqlite3.connect(database) as connection:
        return {row[1]: row for row in connection.execute(f"PRAGMA table_info({table})")}


def insert_task(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'movimentacao@example.com', 'hash', 1, 0, 1, 'Pessoa Autora',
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
            ) VALUES (?, ?, 'Tarefa legada', NULL, NULL, 'medium',
                      NULL, 0, NULL, '2026-01-10 09:00:00', '2026-02-20 15:30:00')
            """,
            (sqlite_id(TASK_ID), sqlite_id(COLUMN_ID)),
        )


def test_migration_da_ultima_movimentacao_faz_backfill_e_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "ultima-movimentacao.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    insert_task(database)

    assert "moved_at" not in columns(database, "tasks")

    run_alembic(database, "upgrade", REVISAO_MOVIMENTACAO)

    tarefas = columns(database, "tasks")
    assert tarefas["moved_at"][3] == 1  # NOT NULL
    with sqlite3.connect(database) as connection:
        preenchida = connection.execute(
            "SELECT moved_at, updated_at FROM tasks WHERE id = ?", (sqlite_id(TASK_ID),)
        ).fetchone()
    assert preenchida[0] == "2026-02-20 15:30:00"
    assert preenchida[0] == preenchida[1]

    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE tasks SET moved_at = '2026-03-01 10:00:00' WHERE id = ?",
            (sqlite_id(TASK_ID),),
        )
        atualizada = connection.execute(
            "SELECT moved_at FROM tasks WHERE id = ?", (sqlite_id(TASK_ID),)
        ).fetchone()
    assert atualizada == ("2026-03-01 10:00:00",)

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    assert "moved_at" not in columns(database, "tasks")
    with sqlite3.connect(database) as connection:
        tarefa = connection.execute(
            "SELECT title FROM tasks WHERE id = ?", (sqlite_id(TASK_ID),)
        ).fetchone()
    assert tarefa == ("Tarefa legada",)
