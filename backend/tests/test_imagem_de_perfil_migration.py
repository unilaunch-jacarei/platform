import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).parents[1]

USER_ID = "11111111-1111-1111-1111-111111111111"
IMAGEM_ID = "33333333-3333-3333-3333-333333333333"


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


def columns(database: Path, table: str) -> dict[str, tuple]:
    with sqlite3.connect(database) as connection:
        return {row[1]: row for row in connection.execute(f"PRAGMA table_info({table})")}


def insert_user(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'foto@example.com', 'hash', 1, 0, 1, 'Pessoa da Foto',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (USER_ID,),
        )


def test_migration_de_imagem_de_perfil_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "imagem-de-perfil.db"
    run_alembic(database, "upgrade", "0025_notificacoes")
    insert_user(database)

    antes = columns(database, "usuarios")
    assert "imagem_id" not in antes
    assert "imagem_atualizada_em" not in antes

    run_alembic(database, "upgrade", "0026_imagens_de_perfil")

    depois = columns(database, "usuarios")
    assert depois["imagem_id"][3] == 0  # nullable
    assert depois["imagem_id"][4] is None  # sem default: sem backfill
    assert depois["imagem_atualizada_em"][3] == 0
    assert depois["imagem_atualizada_em"][4] is None

    with sqlite3.connect(database) as connection:
        conta = connection.execute(
            "SELECT nome, imagem_id, imagem_atualizada_em FROM usuarios WHERE id = ?",
            (USER_ID,),
        ).fetchone()
    assert conta == ("Pessoa da Foto", None, None)

    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE usuarios SET imagem_id = ?, imagem_atualizada_em = CURRENT_TIMESTAMP "
            "WHERE id = ?",
            (IMAGEM_ID.replace("-", ""), USER_ID),
        )
        salva = connection.execute(
            "SELECT imagem_id, imagem_atualizada_em FROM usuarios WHERE id = ?",
            (USER_ID,),
        ).fetchone()
    assert salva[0] == IMAGEM_ID.replace("-", "")
    assert salva[1] is not None

    run_alembic(database, "downgrade", "0025_notificacoes")

    revertido = columns(database, "usuarios")
    assert "imagem_id" not in revertido
    assert "imagem_atualizada_em" not in revertido
    with sqlite3.connect(database) as connection:
        preservada = connection.execute(
            "SELECT nome FROM usuarios WHERE id = ?", (USER_ID,)
        ).fetchone()
    assert preservada == ("Pessoa da Foto",)
