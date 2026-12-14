import importlib.util
import sqlite3
from pathlib import Path

import pytest
from migration_helpers import run_alembic, sqlite_id

from backend.domains.boards.catalog import TECHNOLOGY_SEEDS
from backend.domains.leads.catalog import catalog_uuid, normalize_catalog_name

REVISAO_ANTERIOR = "0032_ultima_movimentacao"
REVISAO_TECNOLOGIAS = "0033_tecnologias_da_tarefa"
CAMINHO_MIGRATION = (
    Path(__file__).parents[1] / "migrations" / "versions" / "0033_tecnologias_da_tarefa.py"
)

USER_ID = "11111111-1111-1111-1111-111111111111"
BOARD_ID = "22222222-2222-2222-2222-222222222222"
COLUMN_ID = "33333333-3333-3333-3333-333333333333"
TASK_ID = "44444444-4444-4444-4444-444444444444"


def conectar(database: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def insert_task(database: Path) -> None:
    with conectar(database) as connection:
        connection.execute(
            """
            INSERT INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'tecnologias@example.com', 'hash', 1, 0, 1, 'Pessoa Autora',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(USER_ID),),
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Quadro', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(BOARD_ID), sqlite_id(USER_ID)),
        )
        connection.execute(
            """
            INSERT INTO board_columns (
                id, board_id, name, status, position, created_at, updated_at
            ) VALUES (?, ?, 'A Fazer', 'todo', 0, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(COLUMN_ID), sqlite_id(BOARD_ID)),
        )
        connection.execute(
            """
            INSERT INTO tasks (
                id, column_id, title, description, assignee_id, priority,
                due_date, position, completed_at, moved_at, created_at, updated_at
            ) VALUES (?, ?, 'Tarefa legada', NULL, NULL, 'medium',
                      NULL, 0, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(TASK_ID), sqlite_id(COLUMN_ID)),
        )


def colunas(database: Path, table: str) -> dict[str, tuple]:
    with sqlite3.connect(database) as connection:
        return {row[1]: row for row in connection.execute(f"PRAGMA table_info({table})")}


def indices(database: Path, table: str) -> dict[str, tuple[str, ...]]:
    with sqlite3.connect(database) as connection:
        rows = connection.execute(f"PRAGMA index_list({table})").fetchall()
        result = {}
        for row in rows:
            columns = [
                info[2] for info in connection.execute(f"PRAGMA index_info({row[1]})").fetchall()
            ]
            result[row[1]] = tuple(columns)
        return result


def test_migration_das_tecnologias_cria_seed_relacao_e_e_simetrica(tmp_path: Path) -> None:
    database = tmp_path / "tecnologias.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    insert_task(database)

    assert "area_id" not in colunas(database, "tasks")
    assert "technologies" not in {
        row[0]
        for row in sqlite3.connect(database).execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }

    run_alembic(database, "upgrade", REVISAO_TECNOLOGIAS)

    tecnologias = colunas(database, "technologies")
    assert {
        "id",
        "name",
        "normalized_name",
        "status",
        "merged_into_id",
        "reviewed_by_id",
        "reviewed_at",
        "created_at",
        "updated_at",
    } <= set(tecnologias)
    assert tecnologias["name"][3] == 1
    assert tecnologias["normalized_name"][3] == 1
    assert tecnologias["status"][3] == 1
    assert tecnologias["merged_into_id"][3] == 0
    assert tecnologias["reviewed_at"][3] == 0

    assert "ix_technologies_status" in indices(database, "technologies")

    tarefas = colunas(database, "tasks")
    assert tarefas["area_id"][3] == 0  # nullable

    with conectar(database) as connection:
        tarefa_foreign_keys = {
            row[3]: row[2]
            for row in connection.execute("PRAGMA foreign_key_list(tasks)").fetchall()
        }
        assert tarefa_foreign_keys["area_id"] == "interest_areas"

        semeadas = connection.execute(
            """
            SELECT name, status FROM technologies
            WHERE name IN ('Python', 'Spring', 'PostgreSQL') ORDER BY name
            """
        ).fetchall()
        assert semeadas == [
            ("PostgreSQL", "approved"),
            ("Python", "approved"),
            ("Spring", "approved"),
        ]
        assert connection.execute(
            "SELECT count(*) FROM technologies WHERE status <> 'approved'"
        ).fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM technologies").fetchone()[0] >= 15

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO technologies (id, name, normalized_name, status, created_at, updated_at)
                VALUES (?, 'Tecnologia inválida', 'tecnologia invalida', 'errado',
                        CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (sqlite_id("55555555-5555-5555-5555-555555555555"),),
            )
        connection.rollback()

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                UPDATE technologies SET merged_into_id = id
                WHERE name = 'Python'
                """
            )
        connection.rollback()

    assert {"task_id", "technology_id", "created_at"} <= set(colunas(database, "task_technologies"))
    indices_relacao = indices(database, "task_technologies")
    assert ("task_id",) in indices_relacao.values()
    assert ("technology_id",) in indices_relacao.values()

    with conectar(database) as connection:
        relacionamento_fk = {
            row[3]: (row[2], row[6])
            for row in connection.execute("PRAGMA foreign_key_list(task_technologies)").fetchall()
        }
        assert relacionamento_fk["task_id"] == ("tasks", "CASCADE")
        assert relacionamento_fk["technology_id"] == ("technologies", "RESTRICT")

        python_id = connection.execute(
            "SELECT id FROM technologies WHERE name = 'Python'"
        ).fetchone()[0]
        connection.execute(
            """
            INSERT INTO task_technologies (task_id, technology_id)
            VALUES (?, ?)
            """,
            (sqlite_id(TASK_ID), python_id),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO task_technologies (task_id, technology_id)
                VALUES (?, ?)
                """,
                (sqlite_id(TASK_ID), python_id),
            )
        connection.rollback()

        connection.execute(
            """
            INSERT INTO task_technologies (task_id, technology_id)
            VALUES (?, ?)
            """,
            (sqlite_id(TASK_ID), python_id),
        )
        connection.execute("DELETE FROM tasks WHERE id = ?", (sqlite_id(TASK_ID),))
        assert connection.execute("SELECT count(*) FROM task_technologies").fetchone() == (0,)

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    assert "area_id" not in colunas(database, "tasks")
    tables = {
        row[0]
        for row in sqlite3.connect(database).execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    assert "technologies" not in tables
    assert "task_technologies" not in tables
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT count(*) FROM tasks").fetchone() == (0,)


def test_migracao_liga_area_existente_sem_duplicar_catalogo(tmp_path: Path) -> None:
    database = tmp_path / "tecnologias-area.db"
    run_alembic(database, "upgrade", REVISAO_TECNOLOGIAS)
    with conectar(database) as connection:
        areas = connection.execute("SELECT id, name FROM interest_areas ORDER BY name").fetchall()
        assert "Backend" in [name for _, name in areas]
        backend_id = next(area_id for area_id, name in areas if name == "Backend")
        assert connection.execute("SELECT count(*) FROM interest_areas").fetchone()[0] == len(areas)

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)
    run_alembic(database, "upgrade", REVISAO_TECNOLOGIAS)

    with conectar(database) as connection:
        assert connection.execute(
            "SELECT count(*) FROM interest_areas WHERE id = ?", (backend_id,)
        ).fetchone() == (1,)
        assert connection.execute(
            "SELECT name FROM interest_areas WHERE id = ?", (backend_id,)
        ).fetchone() == ("Backend",)


def test_seed_de_tecnologias_tem_ids_estaveis_e_nomes_normalizados_unicos() -> None:
    assert len({seed.id for seed in TECHNOLOGY_SEEDS}) == len(TECHNOLOGY_SEEDS)
    assert all(
        seed.id == catalog_uuid("technology", normalize_catalog_name(seed.name))
        for seed in TECHNOLOGY_SEEDS
    )
    assert len({normalize_catalog_name(seed.name) for seed in TECHNOLOGY_SEEDS}) == len(
        TECHNOLOGY_SEEDS
    )
    assert "Python" in {seed.name for seed in TECHNOLOGY_SEEDS}


def test_seed_normalizado_da_migration_bate_com_catalogo_da_aplicacao() -> None:
    spec = importlib.util.spec_from_file_location("migration_0033_tecnologias", CAMINHO_MIGRATION)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    nomes_migration = tuple(migration.TECHNOLOGY_NAMES)
    assert nomes_migration == tuple(seed.name for seed in TECHNOLOGY_SEEDS)
    assert {migration.normalize_name(nome) for nome in nomes_migration} == {
        normalize_catalog_name(seed.name) for seed in TECHNOLOGY_SEEDS
    }
    assert {
        migration.stable_id("technology", migration.normalize_name(seed.name))
        for seed in TECHNOLOGY_SEEDS
    } == {seed.id for seed in TECHNOLOGY_SEEDS}
