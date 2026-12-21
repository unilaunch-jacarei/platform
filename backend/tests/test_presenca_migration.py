import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
BASE_REVISION = "0015_conexoes"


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


def _presenca_column(database: Path) -> str | None:
    with sqlite3.connect(database) as connection:
        columns = {row[1]: row for row in connection.execute("PRAGMA table_info(usuarios)")}
    return columns["presenca"][4] if "presenca" in columns else None


def test_presenca_migration_adiciona_coluna_e_downgrade_simetrico(tmp_path: Path) -> None:
    database = tmp_path / "presenca.db"
    run_alembic(database, "upgrade", BASE_REVISION)

    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO usuarios (id, email, hashed_password, papel_conta, nome, is_active, "
            "is_superuser, is_verified, created_at, updated_at) VALUES "
            "('11111111-1111-1111-1111-111111111111', 'ana@unilaunch.org', 'x', 'desenvolvedor', "
            "'Ana', 1, 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
        )

    run_alembic(database, "upgrade", "head")

    assert _presenca_column(database) is not None
    with sqlite3.connect(database) as connection:
        row = connection.execute("SELECT presenca FROM usuarios WHERE email='ana@unilaunch.org'")
        assert row.fetchone()[0] == "online"
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE usuarios SET presenca = 'dormindo' WHERE email='ana@unilaunch.org'"
            )

    run_alembic(database, "downgrade", BASE_REVISION)

    assert _presenca_column(database) is None
