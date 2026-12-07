import os
import sqlite3
import subprocess
import sys
from pathlib import Path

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


def _tables(connection: sqlite3.Connection) -> set[str]:
    return {
        row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }


def _count(connection: sqlite3.Connection, table: str) -> int:
    return connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def _indexes(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA index_list('{table}')")}


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info('{table}')")}


def _index_sql(connection: sqlite3.Connection, name: str) -> str:
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'index' AND name = ?", (name,)
    ).fetchone()
    return row[0] if row and row[0] else ""


def _unique_index_columns(connection: sqlite3.Connection, table: str) -> set[frozenset[str]]:
    indexes: set[frozenset[str]] = set()
    for _seq, name, unique, _origin, _partial in connection.execute(
        f"PRAGMA index_list('{table}')"
    ):
        if unique:
            indexes.add(
                frozenset(row[2] for row in connection.execute(f"PRAGMA index_info('{name}')"))
            )
    return indexes


def _seed_previous_sprints(connection: sqlite3.Connection) -> None:
    """Dados representativos de S1 (auth), S2 (kanban) e S3 (badges/ponto)."""
    connection.execute(
        """
        INSERT INTO usuarios (
            id, email, hashed_password, is_active, is_superuser, is_verified, nome
        ) VALUES ('11111111-1111-1111-1111-111111111111', 'aluno@example.com', 'hash',
                  1, 0, 1, 'Aluno')
        """
    )
    connection.execute(
        """
        INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
        VALUES ('22222222-2222-2222-2222-222222222222', 'Projeto Alfa',
                'Projeto das sprints anteriores',
                '11111111-1111-1111-1111-111111111111', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """
    )
    connection.execute(
        """
        INSERT INTO board_columns (id, board_id, name, position)
        VALUES ('33333333-3333-3333-3333-333333333333',
                '22222222-2222-2222-2222-222222222222', 'A Fazer', 0)
        """
    )
    connection.execute(
        """
        INSERT INTO tasks (id, column_id, title, position)
        VALUES ('44444444-4444-4444-4444-444444444444',
                '33333333-3333-3333-3333-333333333333', 'Tarefa anterior', 0)
        """
    )
    connection.execute(
        """
        INSERT INTO badges (id, name, grant_type)
        VALUES ('55555555-5555-5555-5555-555555555555', 'Destaque', 'merit')
        """
    )
    connection.execute(
        """
        INSERT INTO user_badges (id, user_id, badge_id, awarded_at)
        VALUES ('66666666-6666-6666-6666-666666666666',
                '11111111-1111-1111-1111-111111111111',
                '55555555-5555-5555-5555-555555555555', CURRENT_TIMESTAMP)
        """
    )
    connection.execute(
        """
        INSERT INTO time_entries (id, user_id, board_id, started_at)
        VALUES ('77777777-7777-7777-7777-777777777777',
                '11111111-1111-1111-1111-111111111111',
                '22222222-2222-2222-2222-222222222222', CURRENT_TIMESTAMP)
        """
    )


def test_feed_migration_sobre_base_das_sprints_anteriores(tmp_path: Path) -> None:
    database = tmp_path / "feed.db"
    run_alembic(database, "upgrade", "0015_badge_appearance")

    with sqlite3.connect(database) as connection:
        _seed_previous_sprints(connection)

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        tables = _tables(connection)
        assert {
            "posts",
            "comments",
            "post_likes",
            "post_bookmarks",
            "comment_likes",
        } <= tables

        # Dados das sprints anteriores preservados pela migração.
        assert _count(connection, "usuarios") == 1
        assert _count(connection, "boards") == 1
        assert _count(connection, "board_columns") == 1
        assert _count(connection, "tasks") == 1
        assert _count(connection, "badges") == 1
        assert _count(connection, "user_badges") == 1
        assert _count(connection, "time_entries") == 1

        # Timeline indexada por data, tipo e projeto.
        assert {
            "ix_posts_created_at",
            "ix_posts_post_type_created_at",
            "ix_posts_project_id_created_at",
            "uq_posts_event_type_event_id",
        } <= _indexes(connection, "posts")

        # O evento automático é único e a visibilidade acompanha o quadro.
        assert frozenset({"event_type", "event_id"}) in _unique_index_columns(connection, "posts")
        assert "WHERE event_id IS NOT NULL" in _index_sql(
            connection, "uq_posts_event_type_event_id"
        )
        assert "visibility" in _columns(connection, "posts")

        # Uma curtida e um salvamento por usuário/publicação.
        assert frozenset({"post_id", "user_id"}) in _unique_index_columns(connection, "post_likes")
        assert frozenset({"post_id", "user_id"}) in _unique_index_columns(
            connection, "post_bookmarks"
        )
        assert frozenset({"comment_id", "user_id"}) in _unique_index_columns(
            connection, "comment_likes"
        )

    # O downgrade remove as tabelas/índices do feed e mantém os dados anteriores.
    run_alembic(database, "downgrade", "0015_badge_appearance")
    with sqlite3.connect(database) as connection:
        tables = _tables(connection)
        assert not ({"posts", "comments", "post_likes", "post_bookmarks", "comment_likes"} & tables)
        remaining_indexes = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'index'")
        }
        assert "ix_posts_post_type_created_at" not in remaining_indexes
        assert "uq_posts_event_type_event_id" not in remaining_indexes
        assert "visibility" not in _columns(connection, "posts")
        assert _count(connection, "usuarios") == 1
        assert _count(connection, "tasks") == 1
        assert _count(connection, "user_badges") == 1

    run_alembic(database, "upgrade", "head")


def test_visibilidade_e_backfill_das_publicacoes_existentes(tmp_path: Path) -> None:
    database = tmp_path / "visibility.db"
    run_alembic(database, "upgrade", "0020_activity_event_unique")

    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified, nome
            ) VALUES ('11111111-1111-1111-1111-111111111111', 'autor@example.com', 'hash',
                      1, 0, 1, 'Autor')
            """
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES ('22222222-2222-2222-2222-222222222222', 'Projeto',
                    'Projeto de teste', '11111111-1111-1111-1111-111111111111',
                    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        connection.executemany(
            """
            INSERT INTO posts (
                id, user_id, author_type, post_type, content, project_id, is_edited,
                created_at, updated_at
            ) VALUES (?, '11111111-1111-1111-1111-111111111111', 'system', 'task', ?,
                      ?, 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            [
                (
                    "33333333-3333-3333-3333-333333333333",
                    "do projeto",
                    "22222222-2222-2222-2222-222222222222",
                ),
                ("44444444-4444-4444-4444-444444444444", "global", None),
            ],
        )

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        rows = dict(connection.execute("SELECT id, visibility FROM posts ORDER BY id").fetchall())
        assert rows == {
            "33333333-3333-3333-3333-333333333333": "project",
            "44444444-4444-4444-4444-444444444444": "public",
        }

    run_alembic(database, "downgrade", "0020_activity_event_unique")
    with sqlite3.connect(database) as connection:
        assert "visibility" not in _columns(connection, "posts")
