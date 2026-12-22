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


def test_account_role_migration_backfills_and_downgrades_symmetrically(tmp_path: Path) -> None:
    database = tmp_path / "papel_conta.db"
    run_alembic(database, "upgrade", "0012_time_entries")

    user_id = "11111111-1111-1111-1111-111111111111"
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'dev@example.com', 'hash', 1, 0, 1, 'Dev',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (user_id,),
        )

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(usuarios)")}
        papel = connection.execute("SELECT papel_conta FROM usuarios WHERE id = ?", (user_id,))
        papel = papel.fetchone()[0]
        # O check constraint rejeita papel fora do domínio.
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE usuarios SET papel_conta = 'moderador'")

    assert "papel_conta" in columns
    assert papel == "desenvolvedor"

    run_alembic(database, "downgrade", "0012_time_entries")

    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(usuarios)")}
        users_table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='usuarios'"
        ).fetchone()
        constraint_names = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='usuarios'"
            )
        ]

    assert "papel_conta" not in columns
    assert users_table is not None
    assert "ck_usuarios_papel_conta" not in constraint_names

    run_alembic(database, "upgrade", "head")
