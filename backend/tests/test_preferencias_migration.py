import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
REVISAO_ANTERIOR = "0022_dashboard_indicators"
REVISAO = "0023_preferencias"
USUARIO = "11111111-1111-1111-1111-111111111111"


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


def table_names(database: Path) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }


def column_names(database: Path, table: str) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def insert_usuario(connection: sqlite3.Connection, email: str = "membro@example.com") -> None:
    connection.execute(
        """
        INSERT INTO usuarios (
            id, email, hashed_password, is_active, is_superuser, is_verified,
            nome, created_at, updated_at
        ) VALUES (?, ?, 'hash', 1, 0, 1, 'Membro', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (USUARIO, email),
    )


def test_migration_cria_e_remove_tabela_de_preferencias(tmp_path: Path) -> None:
    database = tmp_path / "preferencias.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    assert "usuario_preferencias" not in table_names(database)

    run_alembic(database, "upgrade", REVISAO)

    assert column_names(database, "usuario_preferencias") == {
        "id",
        "user_id",
        "tema",
        "notificar_interacoes",
        "notificar_badges",
        "notificar_tarefas",
        "created_at",
        "updated_at",
    }

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    assert "usuario_preferencias" not in table_names(database)


def test_migration_usa_padroes_de_notificacao_ligada_e_tema_escuro(tmp_path: Path) -> None:
    database = tmp_path / "preferencias-padroes.db"
    run_alembic(database, "upgrade", REVISAO)

    with sqlite3.connect(database) as connection:
        insert_usuario(connection)
        connection.execute(
            "INSERT INTO usuario_preferencias (id, user_id) VALUES (?, ?)",
            ("22222222-2222-2222-2222-222222222222", USUARIO),
        )
        tema, interacoes, badges, tarefas = connection.execute(
            """
            SELECT tema, notificar_interacoes, notificar_badges, notificar_tarefas
            FROM usuario_preferencias WHERE user_id = ?
            """,
            (USUARIO,),
        ).fetchone()
        timestamps = connection.execute(
            "SELECT created_at, updated_at FROM usuario_preferencias WHERE user_id = ?",
            (USUARIO,),
        ).fetchone()

    assert tema == "dark"
    assert (interacoes, badges, tarefas) == (1, 1, 1)
    assert all(timestamp is not None for timestamp in timestamps)


def test_migration_restringe_preferencias_por_usuario_e_tema(tmp_path: Path) -> None:
    database = tmp_path / "preferencias-restricoes.db"
    run_alembic(database, "upgrade", REVISAO)

    with sqlite3.connect(database) as connection:
        insert_usuario(connection)
        connection.execute(
            "INSERT INTO usuario_preferencias (id, user_id) VALUES (?, ?)",
            ("22222222-2222-2222-2222-222222222222", USUARIO),
        )

    with pytest.raises(sqlite3.IntegrityError):
        with sqlite3.connect(database) as connection:
            connection.execute(
                "INSERT INTO usuario_preferencias (id, user_id) VALUES (?, ?)",
                ("33333333-3333-3333-3333-333333333333", USUARIO),
            )

    with pytest.raises(sqlite3.IntegrityError):
        with sqlite3.connect(database) as connection:
            connection.execute(
                "UPDATE usuario_preferencias SET tema = 'neon' WHERE user_id = ?",
                (USUARIO,),
            )


def test_migration_remove_preferencias_em_cascata_com_a_conta(tmp_path: Path) -> None:
    database = tmp_path / "preferencias-cascata.db"
    run_alembic(database, "upgrade", REVISAO)

    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        insert_usuario(connection)
        connection.execute(
            "INSERT INTO usuario_preferencias (id, user_id) VALUES (?, ?)",
            ("22222222-2222-2222-2222-222222222222", USUARIO),
        )
        connection.execute("DELETE FROM usuarios WHERE id = ?", (USUARIO,))
        restantes = connection.execute("SELECT count(*) FROM usuario_preferencias").fetchone()[0]

    assert restantes == 0
