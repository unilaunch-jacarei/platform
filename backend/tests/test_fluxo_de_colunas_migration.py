import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).parents[1]
REVISAO_ANTERIOR = "0030_origem_do_comentario"
REVISAO_FLUXO = "0031_fluxo_de_colunas"

USER_ID = "11111111-1111-1111-1111-111111111111"
QUADRO_LEGADO = "22222222-2222-2222-2222-222222222222"
QUADRO_COM_NOVAS = "33333333-3333-3333-3333-333333333333"
QUADRO_COM_TESTE = "44444444-4444-4444-4444-444444444444"

COLUNAS_LEGADAS = (
    ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1", "A Fazer", "backlog", 0),
    ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2", "Em andamento", "in_progress", 1),
    ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3", "Em review", "review", 2),
    ("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4", "Concluído", "done", 3),
)
TAREFAS_LEGADAS = (
    ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1", "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1"),
    ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2", "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2"),
    ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3", "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3"),
    ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4", "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa4"),
)

FLUXO_ESPERADO = (
    ("Backlog", "backlog", 0),
    ("Em refinamento", "refinement", 1),
    ("A Fazer", "todo", 2),
    ("Em andamento", "in_progress", 3),
    ("Pronto pra testes", "ready_for_testing", 4),
    ("Em teste", "testing", 5),
    ("Concluído", "done", 6),
)
FLUXO_LEGADO = (
    ("A Fazer", "backlog", 0),
    ("Em andamento", "in_progress", 1),
    ("Em review", "review", 2),
    ("Concluído", "done", 3),
)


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


def sqlite_id(value: str) -> str:
    return value.replace("-", "")


def conectar(database: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(database)
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def semear(
    database: Path,
    quadro_id: str,
    colunas: tuple[tuple[str, str, str, int], ...],
    tarefas: tuple[tuple[str, str], ...],
) -> None:
    with conectar(database) as connection:
        connection.execute(
            """
            INSERT OR IGNORE INTO usuarios (
                id, email, hashed_password, is_active, is_superuser, is_verified,
                nome, created_at, updated_at
            ) VALUES (?, 'quadros@example.com', 'hash', 1, 0, 1, 'Pessoa',
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(USER_ID),),
        )
        connection.execute(
            """
            INSERT INTO boards (id, title, description, owner_id, created_at, updated_at)
            VALUES (?, 'Quadro', NULL, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (sqlite_id(quadro_id), sqlite_id(USER_ID)),
        )
        connection.executemany(
            """
            INSERT INTO board_columns (
                id, board_id, name, status, position, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            [
                (sqlite_id(coluna_id), sqlite_id(quadro_id), nome, status, posicao)
                for coluna_id, nome, status, posicao in colunas
            ],
        )
        connection.executemany(
            """
            INSERT INTO tasks (
                id, column_id, title, description, assignee_id, priority,
                due_date, position, completed_at, created_at, updated_at
            ) VALUES (?, ?, 'Tarefa', NULL, NULL, 'medium', NULL, 0, NULL,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            [(sqlite_id(tarefa_id), sqlite_id(coluna_id)) for tarefa_id, coluna_id in tarefas],
        )


def colunas_do_quadro(
    connection: sqlite3.Connection, quadro_id: str
) -> list[tuple[str, str, str, int]]:
    return connection.execute(
        """
        SELECT id, name, status, position FROM board_columns
        WHERE board_id = ? ORDER BY position
        """,
        (sqlite_id(quadro_id),),
    ).fetchall()


def tarefas_por_coluna(connection: sqlite3.Connection) -> dict[str, str]:
    return {
        row[0]: row[1] for row in connection.execute("SELECT id, column_id FROM tasks").fetchall()
    }


def test_migration_do_fluxo_converte_quadro_legado_e_preserva_tarefas(tmp_path: Path) -> None:
    database = tmp_path / "fluxo-legado.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    semear(database, QUADRO_LEGADO, COLUNAS_LEGADAS, TAREFAS_LEGADAS)

    run_alembic(database, "upgrade", REVISAO_FLUXO)

    with conectar(database) as connection:
        colunas = colunas_do_quadro(connection, QUADRO_LEGADO)
        tarefas = tarefas_por_coluna(connection)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE board_columns SET status = 'review' WHERE id = ?",
                (sqlite_id(COLUNAS_LEGADAS[0][0]),),
            )
        connection.rollback()

    assert [(nome, status, posicao) for _, nome, status, posicao in colunas] == list(FLUXO_ESPERADO)
    ids_legados = {sqlite_id(coluna_id) for coluna_id, *_ in COLUNAS_LEGADAS}
    assert {coluna[0] for coluna in colunas if coluna[0] in ids_legados} == ids_legados
    assert tarefas == {
        sqlite_id(tarefa_id): sqlite_id(coluna_id) for tarefa_id, coluna_id in TAREFAS_LEGADAS
    }

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        colunas = colunas_do_quadro(connection, QUADRO_LEGADO)
        tarefas = tarefas_por_coluna(connection)

    assert [(nome, status, posicao) for _, nome, status, posicao in colunas] == list(FLUXO_LEGADO)
    assert {coluna[0] for coluna in colunas} == ids_legados
    assert tarefas == {
        sqlite_id(tarefa_id): sqlite_id(coluna_id) for tarefa_id, coluna_id in TAREFAS_LEGADAS
    }


def test_downgrade_preserva_nomes_customizados_e_consolida_colunas_novas(
    tmp_path: Path,
) -> None:
    """O downgrade só renomeia os padrões novos; tarefas das colunas removidas são consolidadas."""
    database = tmp_path / "fluxo-nomes-customizados.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)
    semear(database, QUADRO_LEGADO, COLUNAS_LEGADAS, TAREFAS_LEGADAS)
    run_alembic(database, "upgrade", REVISAO_FLUXO)

    with conectar(database) as connection:
        colunas = colunas_do_quadro(connection, QUADRO_LEGADO)
        por_status = {status: (coluna_id, nome) for coluna_id, nome, status, _ in colunas}
        todo_id, todo_nome = por_status["todo"]
        ready_id, ready_nome = por_status["ready_for_testing"]
        assert todo_nome == "A Fazer"
        assert ready_nome == "Pronto pra testes"
        connection.execute(
            "UPDATE board_columns SET name = 'Fila do time' WHERE id = ?", (todo_id,)
        )
        connection.execute(
            "UPDATE board_columns SET name = 'Revisão da equipe' WHERE id = ?", (ready_id,)
        )
        tarefa_backlog = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee1"
        tarefa_refinamento = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee2"
        tarefa_teste = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee3"
        for tarefa_id, coluna_id in (
            (tarefa_backlog, por_status["backlog"][0]),
            (tarefa_refinamento, por_status["refinement"][0]),
            (tarefa_teste, por_status["testing"][0]),
        ):
            connection.execute(
                """
                INSERT INTO tasks (
                    id, column_id, title, description, assignee_id, priority,
                    due_date, position, completed_at, created_at, updated_at
                ) VALUES (?, ?, 'Tarefa nova', NULL, NULL, 'medium', NULL, 0, NULL,
                          CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """,
                (tarefa_id, coluna_id),
            )

    run_alembic(database, "downgrade", REVISAO_ANTERIOR)

    with conectar(database) as connection:
        colunas = colunas_do_quadro(connection, QUADRO_LEGADO)
        tarefas = tarefas_por_coluna(connection)

    assert [(nome, status, posicao) for _, nome, status, posicao in colunas] == [
        ("Fila do time", "backlog", 0),
        ("Em andamento", "in_progress", 1),
        ("Revisão da equipe", "review", 2),
        ("Concluído", "done", 3),
    ]
    assert tarefas["eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee1"] == todo_id
    assert tarefas["eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee2"] == todo_id
    assert tarefas["eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee3"] == ready_id


def test_migration_do_fluxo_aproveita_colunas_novas_ja_existentes(tmp_path: Path) -> None:
    database = tmp_path / "fluxo-colunas-novas.db"
    run_alembic(database, "upgrade", REVISAO_ANTERIOR)

    backlog_id = "cccccccc-cccc-cccc-cccc-ccccccccccc1"
    refinamento_id = "dddddddd-dddd-dddd-dddd-ddddddddddd1"
    teste_id = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeee1"
    tarefa_backlog_id = "ffffffff-ffff-ffff-ffff-fffffffffff1"
    tarefa_teste_id = "ffffffff-ffff-ffff-ffff-fffffffffff2"
    colunas_teste_legadas = (
        ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1", "A Fazer", "backlog", 0),
        ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2", "Em andamento", "in_progress", 1),
        ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3", "Em review", "review", 2),
        ("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb4", "Concluído", "done", 3),
    )
    semear(
        database,
        QUADRO_COM_NOVAS,
        COLUNAS_LEGADAS + ((backlog_id, "Backlog", "backlog", 4),),
        TAREFAS_LEGADAS + ((tarefa_backlog_id, backlog_id),),
    )
    semear(
        database,
        QUADRO_COM_TESTE,
        colunas_teste_legadas
        + (
            (refinamento_id, "Em refinamento", "backlog", 4),
            (teste_id, "Em teste", "backlog", 5),
        ),
        ((tarefa_teste_id, teste_id),),
    )

    run_alembic(database, "upgrade", REVISAO_FLUXO)

    with conectar(database) as connection:
        colunas_backlog = colunas_do_quadro(connection, QUADRO_COM_NOVAS)
        colunas_teste = colunas_do_quadro(connection, QUADRO_COM_TESTE)
        tarefas = tarefas_por_coluna(connection)

    assert [(nome, status, posicao) for _, nome, status, posicao in colunas_backlog] == list(
        FLUXO_ESPERADO
    )
    por_status_backlog = {status: coluna_id for coluna_id, _, status, _ in colunas_backlog}
    assert por_status_backlog["backlog"] == sqlite_id(backlog_id)
    assert por_status_backlog["todo"] == sqlite_id(COLUNAS_LEGADAS[0][0])
    assert por_status_backlog["in_progress"] == sqlite_id(COLUNAS_LEGADAS[1][0])
    assert por_status_backlog["ready_for_testing"] == sqlite_id(COLUNAS_LEGADAS[2][0])
    assert por_status_backlog["done"] == sqlite_id(COLUNAS_LEGADAS[3][0])
    assert tarefas[sqlite_id(tarefa_backlog_id)] == sqlite_id(backlog_id)

    assert [(nome, status, posicao) for _, nome, status, posicao in colunas_teste] == list(
        FLUXO_ESPERADO
    )
    por_status_teste = {status: coluna_id for coluna_id, _, status, _ in colunas_teste}
    assert por_status_teste["refinement"] == sqlite_id(refinamento_id)
    assert por_status_teste["todo"] == sqlite_id(colunas_teste_legadas[0][0])
    assert por_status_teste["in_progress"] == sqlite_id(colunas_teste_legadas[1][0])
    assert por_status_teste["ready_for_testing"] == sqlite_id(colunas_teste_legadas[2][0])
    assert por_status_teste["testing"] == sqlite_id(teste_id)
    assert por_status_teste["done"] == sqlite_id(colunas_teste_legadas[3][0])
    assert tarefas[sqlite_id(tarefa_teste_id)] == sqlite_id(teste_id)
