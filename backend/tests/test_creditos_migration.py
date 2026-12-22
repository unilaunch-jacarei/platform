import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
BASE_REVISION = "0017_presenca_viva"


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


def test_0018_upgrade_backfill_e_downgrade_simetrico(tmp_path: Path) -> None:
    database = tmp_path / "creditos_badges.db"
    run_alembic(database, "upgrade", BASE_REVISION)

    user_id = "11111111-1111-1111-1111-111111111111"
    badge_id = "22222222-2222-2222-2222-222222222222"
    ub_id = "33333333-3333-3333-3333-333333333333"

    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO usuarios (id, email, hashed_password, papel_conta, nome, presenca, "
            "is_active, is_superuser, is_verified, created_at, updated_at) VALUES "
            "(?, 'ana@unilaunch.org', 'x', 'desenvolvedor', 'Ana', 'online', 1, 0, 1, "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (user_id,),
        )
        connection.execute(
            "INSERT INTO badges (id, name, description, grant_type, criteria_type, criteria_value, "
            "created_at, updated_at) VALUES (?, 'Primeira Entrega', 'Concluiu 10h', 'automatic', "
            "'hours_worked', 10, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (badge_id,),
        )
        connection.execute(
            "INSERT INTO user_badges (id, user_id, badge_id, awarded_at, created_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (ub_id, user_id, badge_id),
        )

    run_alembic(database, "upgrade", "0018_creditos_e_badges")

    assert {"raridade", "credit_reward"}.issubset(_columns(database, "badges"))
    assert "is_pinned" in _columns(database, "user_badges")
    assert {
        "id",
        "user_id",
        "delta",
        "source_type",
        "source_id",
        "description",
        "created_at",
    }.issubset(_columns(database, "credit_ledger"))

    with sqlite3.connect(database) as connection:
        badge_row = connection.execute(
            "SELECT raridade, credit_reward FROM badges WHERE id = ?", (badge_id,)
        ).fetchone()
        assert badge_row == ("comum", 50)

        ub_row = connection.execute(
            "SELECT is_pinned FROM user_badges WHERE id = ?", (ub_id,)
        ).fetchone()
        assert ub_row == (0,)

        ledger_rows = connection.execute(
            "SELECT user_id, delta, source_type, source_id FROM credit_ledger"
        ).fetchall()
        assert len(ledger_rows) == 1
        assert ledger_rows[0][1] == 50
        assert ledger_rows[0][2] == "badge_award"
        assert ledger_rows[0][3] == ub_id

        # Check constraints
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE badges SET raridade = 'mitica' WHERE id = ?", (badge_id,))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO credit_ledger "
                "(id, user_id, delta, source_type, source_id, description) "
                "VALUES ('44444444-4444-4444-4444-444444444444', ?, 0, 'test', 'z', 'zero')",
                (user_id,),
            )

    run_alembic(database, "downgrade", BASE_REVISION)

    assert "raridade" not in _columns(database, "badges")
    assert "credit_reward" not in _columns(database, "badges")
    assert "is_pinned" not in _columns(database, "user_badges")
    assert _columns(database, "credit_ledger") == set()
