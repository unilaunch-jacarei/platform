"""fluxo de colunas: sete etapas padrão e o status review convertido

Revision ID: 0031_fluxo_de_colunas
Revises: 0030_origem_do_comentario
Create Date: 2026-12-14 00:00:00.000000

O **Quadro** passa a ter sete **Colunas** na ordem do fluxo: Backlog, Em
refinamento, A Fazer, Em andamento, Pronto pra testes, Em teste e Concluído.
A coluna de status ``backlog`` vira A Fazer (``todo``), a de ``review`` vira
Pronto pra testes (``ready_for_testing``) e as demais ausentes são criadas
vazias. As **Tarefas** continuam nas suas colunas, e o downgrade desfaz o
mapeamento, remove as colunas novas e reordena o quadro de volta ao fluxo
anterior. Nomes personalizados das colunas de ``todo`` e
``ready_for_testing`` são preservados; só os nomes padrão novos voltam a
"A Fazer" e "Em review". Limitação do downgrade: as colunas **Backlog**,
**Em refinamento** e **Em teste** são removidas, e suas **Tarefas** são
consolidadas nas colunas antigas equivalentes (**A Fazer** e **Em review**),
porque a constraint anterior não aceita esses status.
"""

import uuid
from datetime import UTC, datetime
from typing import Sequence

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

revision: str = "0031_fluxo_de_colunas"
down_revision: str | Sequence[str] | None = "0030_origem_do_comentario"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STATUS_ANTIGOS = "status IN ('backlog', 'in_progress', 'review', 'done')"
STATUS_NOVOS = (
    "status IN "
    "('backlog', 'refinement', 'todo', 'in_progress', 'ready_for_testing', 'testing', 'done')"
)

FLUXO = (
    ("backlog", "Backlog"),
    ("refinement", "Em refinamento"),
    ("todo", "A Fazer"),
    ("in_progress", "Em andamento"),
    ("ready_for_testing", "Pronto pra testes"),
    ("testing", "Em teste"),
    ("done", "Concluído"),
)
FLUXO_ANTIGO = (
    ("backlog", "A Fazer"),
    ("in_progress", "Em andamento"),
    ("review", "Em review"),
    ("done", "Concluído"),
)
NOMES_POR_STATUS = dict(FLUXO)
NOMES_ANTIGOS_POR_STATUS = dict(FLUXO_ANTIGO)
RANK_ANTIGO = {status: indice for indice, (status, _) in enumerate(FLUXO_ANTIGO)}
NOMES_NOVOS_POR_TEXTO = {
    "backlog": "backlog",
    "em refinamento": "refinement",
    "refinamento": "refinement",
    "refinement": "refinement",
    "em teste": "testing",
    "teste": "testing",
    "testes": "testing",
    "testing": "testing",
    "pronto pra testes": "ready_for_testing",
    "pronto para testes": "ready_for_testing",
    "ready for testing": "ready_for_testing",
    "ready_for_testing": "ready_for_testing",
}


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _tipo_id():
    # SQLite guarda o GUID como texto e bancos legados podem usar formas diferentes.
    return sa.String() if _is_sqlite() else GUID()


def _novo_id():
    return str(uuid.uuid4()) if _is_sqlite() else uuid.uuid4()


def _colunas():
    return sa.table(
        "board_columns",
        sa.column("id", _tipo_id()),
        sa.column("board_id", _tipo_id()),
        sa.column("name", sa.String()),
        sa.column("status", sa.String()),
        sa.column("position", sa.Integer()),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )


def _tarefas():
    return sa.table(
        "tasks",
        sa.column("id", _tipo_id()),
        sa.column("column_id", _tipo_id()),
    )


def _remover_constraint_status() -> None:
    if _is_sqlite():
        with op.batch_alter_table("board_columns", recreate="always") as batch:
            batch.drop_constraint("ck_board_columns_status", type_="check")
    else:
        op.drop_constraint("ck_board_columns_status", "board_columns", type_="check")


def _criar_constraint_status(expressao: str) -> None:
    if _is_sqlite():
        with op.batch_alter_table("board_columns", recreate="always") as batch:
            batch.create_check_constraint("ck_board_columns_status", expressao)
    else:
        op.create_check_constraint("ck_board_columns_status", "board_columns", expressao)


def _status_destino(nome: str, status: str) -> str:
    if status == "review":
        return "ready_for_testing"
    if status in ("in_progress", "done"):
        return status
    if status in ("refinement", "todo", "ready_for_testing", "testing"):
        return status
    if status == "backlog":
        chave = " ".join(nome.split()).casefold()
        if chave in NOMES_NOVOS_POR_TEXTO:
            return NOMES_NOVOS_POR_TEXTO[chave]
        if "review" in chave or "revis" in chave:
            return "ready_for_testing"
        return "todo"
    return status


def _nome_destino(nome: str, status_antigo: str, status_novo: str) -> str:
    if status_antigo == "review":
        return NOMES_POR_STATUS["ready_for_testing"]
    if status_antigo == "backlog" and status_novo != "todo":
        return NOMES_POR_STATUS.get(status_novo, nome)
    if status_antigo == "backlog" and status_novo == "todo":
        return NOMES_POR_STATUS["todo"]
    return nome


def upgrade() -> None:
    _remover_constraint_status()

    bind = op.get_bind()
    colunas = _colunas()
    linhas = bind.execute(
        sa.select(
            colunas.c.id,
            colunas.c.board_id,
            colunas.c.name,
            colunas.c.status,
            colunas.c.position,
        ).order_by(colunas.c.board_id, colunas.c.position, colunas.c.id)
    ).all()

    por_quadro: dict[object, list] = {}
    for linha in linhas:
        por_quadro.setdefault(linha.board_id, []).append(linha)

    agora = datetime.now(UTC)
    for board_id, existentes in por_quadro.items():
        por_status: dict[str, list[tuple[object, str, int]]] = {}
        for linha in existentes:
            destino = _status_destino(linha.name, linha.status)
            nome = _nome_destino(linha.name, linha.status, destino)
            por_status.setdefault(destino, []).append(
                (linha.id, nome, linha.position if linha.position is not None else 0)
            )

        final: list[tuple[object, str, str, bool]] = []
        for status, nome_padrao in FLUXO:
            encontradas = sorted(por_status.get(status, []), key=lambda item: (item[2], item[0]))
            if encontradas:
                final.extend((coluna_id, status, nome, False) for coluna_id, nome, _ in encontradas)
            else:
                final.append((_novo_id(), status, nome_padrao, True))

        for posicao, (coluna_id, status, nome, nova) in enumerate(final):
            if nova:
                bind.execute(
                    colunas.insert().values(
                        id=coluna_id,
                        board_id=board_id,
                        name=nome,
                        status=status,
                        position=posicao,
                        created_at=agora,
                        updated_at=agora,
                    )
                )
            else:
                bind.execute(
                    colunas.update()
                    .where(colunas.c.id == coluna_id)
                    .values(name=nome, status=status, position=posicao)
                )

    _criar_constraint_status(STATUS_NOVOS)


def downgrade() -> None:
    _remover_constraint_status()

    bind = op.get_bind()
    colunas = _colunas()
    tarefas = _tarefas()
    linhas = bind.execute(
        sa.select(
            colunas.c.id,
            colunas.c.board_id,
            colunas.c.name,
            colunas.c.status,
            colunas.c.position,
        ).order_by(colunas.c.board_id, colunas.c.position, colunas.c.id)
    ).all()

    por_quadro: dict[object, list] = {}
    for linha in linhas:
        por_quadro.setdefault(linha.board_id, []).append(linha)

    for existentes in por_quadro.values():
        removidas = [
            linha for linha in existentes if linha.status in ("backlog", "refinement", "testing")
        ]
        ids_removidas = {linha.id for linha in removidas}
        restantes = [linha for linha in existentes if linha.id not in ids_removidas]

        restantes_por_status = {linha.status: linha.id for linha in restantes}
        destino_por_status = {
            "backlog": restantes_por_status.get("todo"),
            "refinement": restantes_por_status.get("todo"),
            "testing": restantes_por_status.get("ready_for_testing")
            or restantes_por_status.get("todo"),
        }
        for status, destino in destino_por_status.items():
            ids = [linha.id for linha in removidas if linha.status == status]
            if ids and destino is not None:
                bind.execute(
                    tarefas.update().where(tarefas.c.column_id.in_(ids)).values(column_id=destino)
                )

        if ids_removidas:
            bind.execute(colunas.delete().where(colunas.c.id.in_(sorted(ids_removidas))))

        convertidas = []
        for linha in restantes:
            status = linha.status
            nome = linha.name
            if status in ("todo", "ready_for_testing"):
                status_antigo = "backlog" if status == "todo" else "review"
                if nome == NOMES_POR_STATUS[status]:
                    nome = NOMES_ANTIGOS_POR_STATUS[status_antigo]
                status = status_antigo
            convertidas.append(
                (
                    RANK_ANTIGO.get(status, len(FLUXO_ANTIGO)),
                    linha.position if linha.position is not None else 0,
                    linha.id,
                    nome,
                    status,
                )
            )
        convertidas.sort()
        for posicao, (_, _, coluna_id, nome, status) in enumerate(convertidas):
            bind.execute(
                colunas.update()
                .where(colunas.c.id == coluna_id)
                .values(name=nome, status=status, position=posicao)
            )

    _criar_constraint_status(STATUS_ANTIGOS)
