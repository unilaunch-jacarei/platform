import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
PREVIOUS_REVISION = "0019_loja_cosmeticos"
TARGET_REVISION = "0020_feed_social"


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


def test_0020_upgrade_cria_tabelas_e_downgrade_simetrico(tmp_path: Path) -> None:
    database = tmp_path / "feed_social.db"
    run_alembic(database, "upgrade", PREVIOUS_REVISION)
    run_alembic(database, "upgrade", TARGET_REVISION)

    assert {
        "social_posts",
        "social_likes",
        "social_saves",
        "social_comments",
    }.issubset(_tables(database))

    assert {
        "id",
        "author_id",
        "board_id",
        "content",
        "created_at",
        "updated_at",
    }.issubset(_columns(database, "social_posts"))
    assert {"id", "post_id", "user_id", "created_at"}.issubset(_columns(database, "social_likes"))
    assert {"id", "post_id", "user_id", "created_at"}.issubset(_columns(database, "social_saves"))
    assert {
        "id",
        "post_id",
        "parent_id",
        "author_id",
        "content",
        "created_at",
        "updated_at",
    }.issubset(_columns(database, "social_comments"))

    run_alembic(database, "downgrade", PREVIOUS_REVISION)
    remaining = _tables(database)
    for table in ("social_posts", "social_likes", "social_saves", "social_comments"):
        assert table not in remaining

    # Upgrade subsequente continua limpo.
    run_alembic(database, "upgrade", TARGET_REVISION)
    assert {
        "social_posts",
        "social_likes",
        "social_saves",
        "social_comments",
    }.issubset(_tables(database))


def test_0020_respeita_constraints_de_conteudo_e_unicidade(tmp_path: Path) -> None:
    database = tmp_path / "feed_social_constraints.db"
    run_alembic(database, "upgrade", TARGET_REVISION)

    user_id = "11111111-1111-1111-1111-111111111111"
    post_id = "22222222-2222-2222-2222-222222222222"
    comment_id = "33333333-3333-3333-3333-333333333333"

    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO usuarios (id, email, hashed_password, papel_conta, nome, presenca, "
            "is_active, is_superuser, is_verified, created_at, updated_at) VALUES "
            "(?, 'ana@unilaunch.org', 'x', 'desenvolvedor', 'Ana', 'online', 1, 0, 1, "
            "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (user_id,),
        )
        connection.execute(
            "INSERT INTO social_posts (id, author_id, board_id, content, created_at, "
                "updated_at) "
            "VALUES (?, ?, NULL, 'Olá comunidade', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (post_id, user_id),
        )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO social_posts (id, author_id, board_id, content, created_at, "
                "updated_at) "
                "VALUES (?, ?, NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                (
                    "44444444-4444-4444-4444-444444444444",
                    user_id,
                    "x" * 501,
                ),
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO social_posts (id, author_id, board_id, content, created_at, "
                "updated_at) "
                "VALUES (?, ?, NULL, '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
                ("55555555-5555-5555-5555-555555555555", user_id),
            )

        connection.execute(
            "INSERT INTO social_comments (id, post_id, parent_id, author_id, content, "
            "created_at, updated_at) VALUES (?, ?, NULL, ?, 'Comentário', CURRENT_TIMESTAMP, "
            "CURRENT_TIMESTAMP)",
            (comment_id, post_id, user_id),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO social_comments (id, post_id, parent_id, author_id, content, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, "
                "CURRENT_TIMESTAMP)",
                (
                    "66666666-6666-6666-6666-666666666666",
                    post_id,
                    comment_id,
                    user_id,
                    "x" * 501,
                ),
            )

        connection.execute(
            "INSERT INTO social_likes (id, post_id, user_id, created_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            ("77777777-7777-7777-7777-777777777777", post_id, user_id),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO social_likes (id, post_id, user_id, created_at) "
                "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                ("88888888-8888-8888-8888-888888888888", post_id, user_id),
            )

        connection.execute(
            "INSERT INTO social_saves (id, post_id, user_id, created_at) "
            "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
            ("99999999-9999-9999-9999-999999999999", post_id, user_id),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO social_saves (id, post_id, user_id, created_at) "
                "VALUES (?, ?, ?, CURRENT_TIMESTAMP)",
                ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", post_id, user_id),
            )
