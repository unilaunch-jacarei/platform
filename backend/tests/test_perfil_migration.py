import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]

USER_ID = "11111111-1111-1111-1111-111111111111"
COURSE_ID = "22222222-2222-2222-2222-222222222222"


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


def table_sql(database: Path, table: str) -> str:
    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table,),
        ).fetchone()
    assert row is not None
    return row[0]


def foreign_keys(database: Path, table: str) -> list[tuple]:
    with sqlite3.connect(database) as connection:
        return list(connection.execute(f"PRAGMA foreign_key_list({table})"))


def insert_user(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'perfil@example.com', 'hash', 1, 0, 1, 'Perfil',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (USER_ID,),
        )


def insert_course(database: Path) -> None:
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO academic_courses (
                id, name, normalized_name, status, created_at, updated_at
            ) VALUES (?, 'Curso de Teste da Migration', 'curso de teste da migration', 'approved',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (COURSE_ID,),
        )


def test_perfil_migration_adds_academic_columns_and_symmetric_downgrade(
    tmp_path: Path,
) -> None:
    database = tmp_path / "perfil.db"
    run_alembic(database, "upgrade", "0022_dashboard_indicators")
    insert_user(database)

    before = columns(database, "usuarios")
    assert "curso_id" not in before
    assert "semestre" not in before
    assert "bio" not in before

    run_alembic(database, "upgrade", "0023_perfil_academico")

    after = columns(database, "usuarios")
    assert after["curso_id"][3] == 0  # nullable
    assert after["curso_id"][4] is None  # sem default: sem backfill
    assert after["semestre"][3] == 0
    assert after["semestre"][4] is None
    assert after["bio"][3] == 0
    assert after["bio"][4] is None

    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT nome, email, curso_id, semestre, bio FROM usuarios WHERE id = ?",
            (USER_ID,),
        ).fetchone()
    assert row == ("Perfil", "perfil@example.com", None, None, None)

    keys = {row[3]: row for row in foreign_keys(database, "usuarios")}
    curso_fk = keys["curso_id"]
    assert curso_fk[2] == "academic_courses"
    assert curso_fk[6] == "RESTRICT"

    schema = table_sql(database, "usuarios")
    assert "ck_usuarios_semestre_range" in schema
    assert "ck_usuarios_bio_max_500" in schema

    run_alembic(database, "downgrade", "0022_dashboard_indicators")

    downgraded = columns(database, "usuarios")
    assert "curso_id" not in downgraded
    assert "semestre" not in downgraded
    assert "bio" not in downgraded
    with sqlite3.connect(database) as connection:
        still_there = connection.execute(
            "SELECT nome FROM usuarios WHERE id = ?", (USER_ID,)
        ).fetchone()
    assert still_there == ("Perfil",)


def test_perfil_migration_enforces_limits_in_database(tmp_path: Path) -> None:
    database = tmp_path / "perfil-limites.db"
    run_alembic(database, "upgrade", "0023_perfil_academico")
    insert_user(database)
    insert_course(database)

    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(
            "UPDATE usuarios SET curso_id = ?, semestre = 12, bio = ? WHERE id = ?",
            (COURSE_ID, "a" * 500, USER_ID),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE usuarios SET semestre = 13 WHERE id = ?", (USER_ID,))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE usuarios SET semestre = 0 WHERE id = ?", (USER_ID,))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE usuarios SET bio = ? WHERE id = ?", ("a" * 501, USER_ID))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("DELETE FROM academic_courses WHERE id = ?", (COURSE_ID,))
