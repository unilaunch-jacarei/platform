import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
REVISAO_ANTERIOR = "0028_mencoes_de_tarefa"
REVISAO_NOTIFICACOES_DE_TAREFA = "0029_notificacoes_de_tarefa"

DESTINATARIO = "11111111-1111-1111-1111-111111111111"
ATOR = "22222222-2222-2222-2222-222222222222"
QUADRO = "33333333-3333-3333-3333-333333333333"
COLUNA = "44444444-4444-4444-4444-444444444444"
TAREFA = "55555555-5555-5555-5555-555555555555"

TIPOS_NOVOS = ("task_comment", "task_reply", "task_mention")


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


def conectar(database: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def colunas(connection: sqlite3.Connection, tabela: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info('{tabela}')")}


def indices(connection: sqlite3.Connection, tabela: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA index_list('{tabela}')")}


def fk(connection: sqlite3.Connection, tabela: str, coluna: str) -> tuple[str, str]:
    for row in connection.execute(f"PRAGMA foreign_key_list('{tabela}')"):
        if row[3] == coluna:
            return row[2], row[6]
    raise AssertionError(f"FK de {tabela}.{coluna} não encontrada")


def _semear_quadro_e_tarefa(connection: sqlite3.Connection) -> None:
    connection.executemany(
        """
        INSERT INTO usuarios (
            id, email, hashed_password, is_active, is_superuser, is_verified, nome
        )
        VALUES (?, ?, 'hash', 1, 0, 1, ?)
        """,
        [
            (DESTINATARIO, "destinatario@example.com", "Destinatário"),
            (ATOR, "ator@example.com", "Autor da ação"),
        ],
    )
    connection.execute(
        """
        INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
        VALUES (?, 'Projeto', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (QUADRO, DESTINATARIO),
    )
    connection.execute(
        """
        INSERT INTO board_columns (
            id, board_id, name, status, position, created_at, updated_at
        ) VALUES (?, ?, 'A Fazer', 'backlog', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (COLUNA, QUADRO),
    )
    connection.execute(
        """
        INSERT INTO tasks (
            id, column_id, title, description, priority, position, created_at, updated_at
        ) VALUES (?, ?, 'Tarefa', NULL, 'medium', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (TAREFA, COLUNA),
    )


def _notificacao(
    connection: sqlite3.Connection,
    *,
    tipo: str,
    evento_tipo: str | None = "task",
    evento_id: str | None = TAREFA,
) -> None:
    connection.execute(
        """
        INSERT INTO notificacoes (
            id, recipient_id, type, actor_id, count, event_type, event_id,
            board_id, post_id, read_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, NULL, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (str(uuid.uuid4()), DESTINATARIO, tipo, ATOR, evento_tipo, evento_id, QUADRO),
    )


def test_migration_adiciona_a_tarefa_e_os_novos_tipos(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-de-tarefa.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        assert "task_id" not in colunas(connection, "notificacoes")

    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES_DE_TAREFA)

    with conectar(database) as connection:
        assert "task_id" in colunas(connection, "notificacoes")
        assert "ix_notificacoes_task_id" in indices(connection, "notificacoes")
        assert fk(connection, "notificacoes", "task_id") == ("tasks", "SET NULL")

        _semear_quadro_e_tarefa(connection)
        for tipo in ("badge", "comment", "reply", "like", "task_assigned", "task_completed"):
            _notificacao(connection, tipo=tipo, evento_tipo=None, evento_id=None)
        for tipo in TIPOS_NOVOS:
            _notificacao(connection, tipo=tipo)
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection, tipo="mention")
        connection.rollback()


def test_migration_preenche_a_tarefa_das_notificacoes_existentes(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-de-tarefa-backfill.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        _semear_quadro_e_tarefa(connection)
        _notificacao(connection, tipo="task_assigned")
        _notificacao(connection, tipo="task_completed")
        connection.commit()

    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES_DE_TAREFA)

    with conectar(database) as connection:
        tarefas = {row[0] for row in connection.execute("SELECT task_id FROM notificacoes")}
        assert tarefas == {TAREFA}


def test_downgrade_remove_a_referencia_e_os_novos_tipos(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-de-tarefa-down.db"
    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES_DE_TAREFA)

    with conectar(database) as connection:
        _semear_quadro_e_tarefa(connection)
        _notificacao(connection, tipo="task_mention")
        _notificacao(connection, tipo="task_assigned")
        connection.commit()

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        assert "task_id" not in colunas(connection, "notificacoes")
        assert "ix_notificacoes_task_id" not in indices(connection, "notificacoes")
        restantes = {row[0] for row in connection.execute("SELECT type FROM notificacoes")}
        assert restantes == {"task_assigned"}

    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES_DE_TAREFA)

    with conectar(database) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection, tipo="mention")
        connection.rollback()
