import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
REVISAO_ANTERIOR = "0022_dashboard_indicators"
REVISAO_NOTIFICACOES = "0024_notificacoes"

DESTINATARIO = "11111111-1111-1111-1111-111111111111"
ATOR = "22222222-2222-2222-2222-222222222222"
QUADRO = "33333333-3333-3333-3333-333333333333"
PUBLICACAO = "44444444-4444-4444-4444-444444444444"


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


def tabelas(connection: sqlite3.Connection) -> set[str]:
    return {
        row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def colunas(connection: sqlite3.Connection, tabela: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info('{tabela}')")}


def indices(connection: sqlite3.Connection, tabela: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA index_list('{tabela}')")}


def sql_do_indice(connection: sqlite3.Connection, nome: str) -> str:
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?", (nome,)
    ).fetchone()
    return row[0] if row and row[0] else ""


def indice_unico_por_colunas(connection: sqlite3.Connection, tabela: str) -> set[frozenset[str]]:
    unicos: set[frozenset[str]] = set()
    for row in connection.execute(f"PRAGMA index_list('{tabela}')"):
        nome, unico = row[1], row[2]
        if unico:
            unicos.add(
                frozenset(info[2] for info in connection.execute(f"PRAGMA index_info('{nome}')"))
            )
    return unicos


def fk(connection: sqlite3.Connection, tabela: str, coluna: str) -> tuple[str, str]:
    for row in connection.execute(f"PRAGMA foreign_key_list('{tabela}')"):
        if row[3] == coluna:
            return row[2], row[6]
    raise AssertionError(f"FK de {tabela}.{coluna} não encontrada")


def _semear_usuarios_e_alvos(connection: sqlite3.Connection) -> None:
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
        INSERT INTO posts (
            id, user_id, author_type, post_type, content, is_edited, created_at, updated_at
        ) VALUES (?, ?, 'user', 'status', 'Publicação', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (PUBLICACAO, DESTINATARIO),
    )


def _notificacao(
    connection: sqlite3.Connection,
    *,
    identificador: str | None = None,
    destinatario: str = DESTINATARIO,
    tipo: str = "like",
    autor: str | None = ATOR,
    contagem: int = 1,
    evento_tipo: str | None = "post",
    evento_id: str | None = PUBLICACAO,
    quadro: str | None = QUADRO,
    publicacao: str | None = PUBLICACAO,
) -> None:
    connection.execute(
        """
        INSERT INTO notificacoes (
            id, recipient_id, type, actor_id, count, event_type, event_id,
            board_id, post_id, read_at, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            identificador or str(uuid.uuid4()),
            destinatario,
            tipo,
            autor,
            contagem,
            evento_tipo,
            evento_id,
            quadro,
            publicacao,
        ),
    )


def test_migration_cria_a_tabela_de_notificacoes(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    with conectar(database) as connection:
        assert "notificacoes" not in tabelas(connection)

    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES)

    with conectar(database) as connection:
        assert "notificacoes" in tabelas(connection)
        assert colunas(connection, "notificacoes") == {
            "id",
            "recipient_id",
            "type",
            "actor_id",
            "count",
            "event_type",
            "event_id",
            "board_id",
            "post_id",
            "read_at",
            "created_at",
            "updated_at",
        }
        assert {
            "ix_notificacoes_recipient_created_at",
            "ix_notificacoes_recipient_unread",
            "uq_notificacoes_recipient_type_event",
        } <= indices(connection, "notificacoes")

        unico = sql_do_indice(connection, "uq_notificacoes_recipient_type_event")
        assert "UNIQUE" in unico
        assert "WHERE event_id IS NOT NULL" in unico
        assert "WHERE read_at IS NULL" in sql_do_indice(
            connection, "ix_notificacoes_recipient_unread"
        )
        assert frozenset({"recipient_id", "type", "event_type", "event_id"}) in (
            indice_unico_por_colunas(connection, "notificacoes")
        )

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        assert "notificacoes" not in tabelas(connection)
        restantes = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert "uq_notificacoes_recipient_type_event" not in restantes


def test_restricao_de_tipo_e_contagem(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-tipos.db"
    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES)

    with conectar(database) as connection:
        _semear_usuarios_e_alvos(connection)
        for tipo in (
            "badge",
            "comment",
            "reply",
            "like",
            "task_assigned",
            "task_completed",
        ):
            _notificacao(
                connection,
                tipo=tipo,
                evento_tipo=None,
                evento_id=None,
            )
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection, tipo="mention", evento_tipo=None, evento_id=None)
        connection.rollback()

        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection, contagem=0)
        connection.rollback()

        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection, evento_tipo="post", evento_id=None)
        connection.rollback()


def test_evento_unico_por_destinatario_e_tipo_com_agregacao(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-unico.db"
    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES)

    with conectar(database) as connection:
        _semear_usuarios_e_alvos(connection)
        _notificacao(connection)
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
            _notificacao(connection)
        connection.rollback()

        _notificacao(connection, tipo="comment")
        _notificacao(connection, destinatario=ATOR, evento_tipo=None, evento_id=None)
        connection.commit()

        connection.execute(
            "UPDATE notificacoes SET count = count + 1 WHERE recipient_id = ? "
            "AND type = 'like' AND event_type = 'post' AND event_id = ?",
            (DESTINATARIO, PUBLICACAO),
        )
        connection.commit()
        contagem = connection.execute(
            "SELECT count FROM notificacoes WHERE recipient_id = ? AND type = 'like'",
            (DESTINATARIO,),
        ).fetchone()[0]
        assert contagem == 2


def test_referencias_preservam_a_notificacao_e_destinatario_remove(tmp_path: Path) -> None:
    database = tmp_path / "notificacoes-fks.db"
    run_alembic(database, "upgrade", REVISAO_NOTIFICACOES)

    with conectar(database) as connection:
        _semear_usuarios_e_alvos(connection)
        _notificacao(connection)
        connection.commit()

        assert fk(connection, "notificacoes", "recipient_id") == ("usuarios", "CASCADE")
        assert fk(connection, "notificacoes", "actor_id") == ("usuarios", "SET NULL")
        assert fk(connection, "notificacoes", "board_id") == ("boards", "SET NULL")
        assert fk(connection, "notificacoes", "post_id") == ("posts", "SET NULL")

        connection.execute("DELETE FROM boards WHERE id = ?", (QUADRO,))
        connection.execute("DELETE FROM posts WHERE id = ?", (PUBLICACAO,))
        connection.execute("DELETE FROM usuarios WHERE id = ?", (ATOR,))
        connection.commit()

        linha = connection.execute(
            "SELECT recipient_id, board_id, post_id, actor_id FROM notificacoes"
        ).fetchone()
        assert linha == (DESTINATARIO, None, None, None)

        connection.execute("DELETE FROM usuarios WHERE id = ?", (DESTINATARIO,))
        connection.commit()

        assert connection.execute("SELECT count(*) FROM notificacoes").fetchone()[0] == 0
