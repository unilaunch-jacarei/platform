import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
BASE_REVISION = "0014_contratacao"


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


def _columns(database: Path) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute("PRAGMA table_info(conexoes)")}


def _indexes(database: Path) -> set[str]:
    with sqlite3.connect(database) as connection:
        return {row[1] for row in connection.execute("PRAGMA index_list(conexoes)")}


def test_conexoes_migration_cria_tabela_e_downgrade_simetrico(tmp_path: Path) -> None:
    database = tmp_path / "conexoes.db"
    run_alembic(database, "upgrade", BASE_REVISION)

    seguir = "11111111-1111-1111-1111-111111111111"
    seguido = "22222222-2222-2222-2222-222222222222"

    run_alembic(database, "upgrade", "head")

    columns = _columns(database)
    indexes = _indexes(database)
    assert columns == {"id", "seguidor_id", "seguido_id", "created_at"}
    assert "uq_conexoes_seguidor_seguido" in indexes or any("seguidor" in name for name in indexes)

    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO conexoes (id, seguidor_id, seguido_id, created_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            ("33333333-3333-3333-3333-333333333333", seguir, seguido),
        )
        # Unicidade seguidor → seguido.
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO conexoes (id, seguidor_id, seguido_id, created_at) "
                "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                ("44444444-4444-4444-4444-444444444444", seguir, seguido),
            )
        # Sem auto-seguir.
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO conexoes (id, seguidor_id, seguido_id, created_at) "
                "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                ("55555555-5555-5555-5555-555555555555", seguir, seguir),
            )

    run_alembic(database, "downgrade", BASE_REVISION)

    with sqlite3.connect(database) as connection:
        table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='conexoes'"
        ).fetchone()
    assert table is None

    run_alembic(database, "upgrade", "head")
    assert _columns(database) == {"id", "seguidor_id", "seguido_id", "created_at"}
