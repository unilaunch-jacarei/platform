import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
PREVIOUS_REVISION = "0018_creditos_e_badges"
TARGET_REVISION = "0019_loja_cosmeticos"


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


def _columns(database: Path, table: str) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _tables(database: Path) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }


def test_0019_upgrade_semeia_16_cosmeticos_e_downgrade_simetrico(tmp_path: Path) -> None:
    database = tmp_path / "loja_cosmeticos.db"
    run_alembic(database, "upgrade", PREVIOUS_REVISION)
    run_alembic(database, "upgrade", TARGET_REVISION)

    assert {
        "cosmeticos",
        "usuario_cosmeticos",
        "usuario_equipamentos",
    }.issubset(_tables(database))
    assert {
        "id",
        "slug",
        "nome",
        "descricao",
        "categoria",
        "raridade",
        "preco_creditos",
        "token_key",
    }.issubset(_columns(database, "cosmeticos"))
    assert {"user_id", "cosmetico_id", "purchased_at"}.issubset(
        _columns(database, "usuario_cosmeticos")
    )
    assert {"user_id", "categoria", "cosmetico_id", "equipped_at"}.issubset(
        _columns(database, "usuario_equipamentos")
    )

    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT slug, categoria, raridade, preco_creditos, token_key FROM cosmeticos"
        ).fetchall()
        assert len(rows) == 16
        assert len({row[0] for row in rows}) == 16
        slug_map = {row[0]: row for row in rows}
        for slug in (
            "neon-violeta",
            "cristal-ciano",
            "aurora-dupla",
            "dourado-lendario",
            "nebulosa-violeta",
            "horizonte-azul",
            "grade-cyber",
            "constelacao-dourada",
            "brilho-sutil",
            "borda-prismatica",
            "vidro-estelar",
            "halo-lendario",
            "construtor",
            "noturno",
            "pioneiro",
            "mentor",
        ):
            assert slug in slug_map
            assert slug_map[slug][1] in {"moldura", "capa", "efeito", "titulo"}
            assert slug_map[slug][2] in {"comum", "rara", "epica", "lendaria"}
            assert slug_map[slug][4] == slug

        for categoria in ("moldura", "capa", "efeito", "titulo"):
            count = connection.execute(
                "SELECT COUNT(*) FROM cosmeticos WHERE categoria = ?", (categoria,)
            ).fetchone()[0]
            assert count == 4

        precos = [row[3] for row in rows]
        assert min(precos) >= 50
        assert max(precos) <= 900

    run_alembic(database, "downgrade", PREVIOUS_REVISION)
    assert "cosmeticos" not in _tables(database)
    assert "usuario_cosmeticos" not in _tables(database)
    assert "usuario_equipamentos" not in _tables(database)

    # Upgrade subsequente volta a semear exatamente os 16 itens.
    run_alembic(database, "upgrade", TARGET_REVISION)
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM cosmeticos").fetchone()[0] == 16


def test_0019_respeita_constraints_de_categoria_e_preco(tmp_path: Path) -> None:
    database = tmp_path / "loja_constraints.db"
    run_alembic(database, "upgrade", TARGET_REVISION)

    with sqlite3.connect(database) as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO cosmeticos (id, slug, nome, descricao, categoria, raridade, "
                "preco_creditos, token_key) VALUES "
                "(?, 'invalido', 'Inválido', 'x', 'avatar', 'comum', 50, 'x')",
                ("22222222-2222-2222-2222-222222222222",),
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO cosmeticos (id, slug, nome, descricao, categoria, raridade, "
                "preco_creditos, token_key) VALUES "
                "(?, 'barato', 'Barato', 'x', 'moldura', 'comum', -1, 'x')",
                ("33333333-3333-3333-3333-333333333333",),
            )
