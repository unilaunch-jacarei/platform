import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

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


def test_contratacao_migration_creates_tables_and_downgrades_symmetrically(
    tmp_path: Path,
) -> None:
    database = tmp_path / "contratacao.db"
    run_alembic(database, "upgrade", "0013_account_role")

    user_id = "11111111-1111-1111-1111-111111111111"
    board_id = "22222222-2222-2222-2222-222222222222"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, papel_conta, created_at, updated_at
            ) VALUES (?, 'gerente@example.com', 'hash', 1, 0, 1, 'Gerente',
                      'gerente', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (user_id,),
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Projeto em Contratação', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (board_id, user_id),
        )

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        board_columns = {row[1] for row in connection.execute("PRAGMA table_info(boards)")}
        estado = connection.execute(
            "SELECT estado FROM boards WHERE id = ?", (board_id,)
        ).fetchone()[0]
        # O check constraint rejeita um Estado de Projeto fora do domínio.
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE boards SET estado = 'pausado'")

        # Unicidade candidato × vaga: uma Candidatura por pessoa por Vaga.
        vaga_id = "33333333-3333-3333-3333-333333333333"
        connection.execute(
            """
            INSERT INTO vagas (id, board_id, titulo, quantidade_pessoas, pagamento_por_hora,
                               created_at, updated_at)
            VALUES (?, ?, 'Dev', 1, 50, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (vaga_id, board_id),
        )
        connection.execute(
            """
            INSERT INTO candidaturas (id, vaga_id, candidato_id, status,
                                      created_at, updated_at)
            VALUES ('44444444-4444-4444-4444-444444444444', ?, ?, 'pendente',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (vaga_id, user_id),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO candidaturas (id, vaga_id, candidato_id, status,
                                          created_at, updated_at)
                VALUES ('55555555-5555-5555-5555-555555555555', ?, ?, 'pendente',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (vaga_id, user_id),
            )
        # A Constraint única por Vaga também é respeitada.
        connection.execute(
            """
            INSERT INTO constraints (id, vaga_id, tipo, horas_por_dia,
                                     created_at, updated_at)
            VALUES ('66666666-6666-6666-6666-666666666666', ?, 'dedicacao_exclusiva_horas_dia',
                    4, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (vaga_id,),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO constraints (id, vaga_id, tipo,
                                         created_at, updated_at)
                VALUES ('77777777-7777-7777-7777-777777777777', ?, 'outra',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (vaga_id,),
            )

    assert {"vagas", "constraints", "candidaturas"} <= tables
    assert {"estado", "desafio", "prazo_dias"} <= board_columns
    assert estado == "contratando"

    run_alembic(database, "downgrade", "0013_account_role")

    with sqlite3.connect(database) as connection:
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        board_columns = {row[1] for row in connection.execute("PRAGMA table_info(boards)")}
        constraint_names = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='boards'"
            )
        }

    assert not ({"vagas", "constraints", "candidaturas"} & tables)
    assert not ({"estado", "desafio", "prazo_dias"} & board_columns)
    assert "ck_boards_estado" not in constraint_names

    run_alembic(database, "upgrade", "head")
