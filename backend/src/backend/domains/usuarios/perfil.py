"""Agregação de leitura do Currículo Vivo público autenticado."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, cast

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.badges.schemas import MAX_PINNED_BADGES, UserBadgeRead
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
    BoardRole,
    Task,
    TaskAuditLog,
)
from backend.domains.companion.models import WorkSession
from backend.domains.conexoes.manager import conexao_manager
from backend.domains.conexoes.models import Conexao
from backend.domains.loja.manager import loja_manager
from backend.domains.loja.schemas import EquipamentosRead
from backend.domains.ponto.models import TimeEntry
from backend.domains.usuarios.models import PapelConta, User
from backend.domains.usuarios.schemas import (
    HoverCardContadoresRead,
    HoverCardRead,
    PerfilAtividadeActorRead,
    PerfilAtividadeItemRead,
    PerfilContadoresRead,
    PerfilPresencaRead,
    PerfilProjetoRead,
    PerfilPublicoRead,
    PerfilTempoResumoRead,
    PerfilVinculoRead,
)
from backend.durations import as_utc, elapsed_seconds, recorded_duration_seconds
from backend.error import NotFoundError

PRESENCA_TTL = timedelta(minutes=5)
_DEFAULT_ATIVIDADE_LIMIT = 20

PresencaEstadoLiteral = Literal["online", "focado", "invisivel", "offline"]


def _normalize_estado(raw: str | None) -> PresencaEstadoLiteral:
    if raw in ("online", "focado", "invisivel", "offline"):
        return cast(PresencaEstadoLiteral, raw)
    return "online"


def _sort_key(value: datetime) -> datetime:
    normalized = as_utc(value)
    return normalized if normalized is not None else datetime.min.replace(tzinfo=UTC)


async def _accessible_board_ids(session: AsyncSession, user: User) -> set[uuid.UUID]:
    if user.is_superuser:
        return set(await session.scalars(select(Board.id)))

    member_board_ids = select(BoardMember.board_id).where(BoardMember.user_id == user.id)
    statement = select(Board.id).where(
        or_(Board.owner_id == user.id, Board.id.in_(member_board_ids))
    )
    return set(await session.scalars(statement))


async def _target_boards(
    session: AsyncSession, target_id: uuid.UUID
) -> tuple[list[Board], dict[uuid.UUID, str]]:
    member_rows = await session.execute(
        select(BoardMember.board_id, BoardMember.role).where(BoardMember.user_id == target_id)
    )
    member_roles = {board_id: role for board_id, role in member_rows.all()}
    board_ids = list(member_roles.keys())

    condition = (
        or_(Board.owner_id == target_id, Board.id.in_(board_ids))
        if board_ids
        else (Board.owner_id == target_id)
    )
    boards = list(
        await session.scalars(select(Board).where(condition).order_by(Board.updated_at.desc()))
    )
    roles: dict[uuid.UUID, str] = {}
    for board in boards:
        roles[board.id] = (
            BoardRole.OWNER.value
            if board.owner_id == target_id
            else member_roles.get(board.id, BoardRole.MEMBER.value)
        )
    return boards, roles


async def _build_presenca(
    session: AsyncSession,
    viewer: User,
    target: User,
    vinculo: PerfilVinculoRead,
    visible_board_ids: set[uuid.UUID],
) -> PerfilPresencaRead:
    is_self = viewer.id == target.id
    raw_estado = _normalize_estado(getattr(target, "presenca", None))
    raw_atividade: str | None = getattr(target, "presenca_atividade", None)
    raw_projeto_id: uuid.UUID | None = getattr(target, "presenca_projeto_id", None)
    raw_visto_em = as_utc(getattr(target, "presenca_visto_em", None))

    open_ponto = await session.scalar(
        select(TimeEntry)
        .where(TimeEntry.user_id == target.id, TimeEntry.ended_at.is_(None))
        .limit(1)
    )

    if is_self:
        ativo = raw_estado != "invisivel"
        projeto_id = open_ponto.board_id if open_ponto is not None else raw_projeto_id
        atividade = raw_atividade
        if open_ponto is not None and not atividade:
            atividade = "trabalhando no Ponto"
        return PerfilPresencaRead(
            estado=raw_estado,
            atividade=atividade,
            projeto_id=projeto_id,
            ativo=ativo,
        )

    can_see_presence = vinculo.seguindo or vinculo.me_segue or vinculo.colegas
    if not can_see_presence or raw_estado == "invisivel":
        return PerfilPresencaRead(estado="offline", atividade=None, projeto_id=None, ativo=False)

    is_recent = raw_visto_em is not None and (datetime.now(UTC) - raw_visto_em) <= PRESENCA_TTL
    if not is_recent and open_ponto is None:
        return PerfilPresencaRead(estado="offline", atividade=None, projeto_id=None, ativo=False)

    if open_ponto is not None:
        projeto_id = open_ponto.board_id if open_ponto.board_id in visible_board_ids else None
        return PerfilPresencaRead(
            estado=raw_estado,
            atividade="trabalhando no Ponto",
            projeto_id=projeto_id,
            ativo=True,
        )

    projeto_id = (
        raw_projeto_id
        if (raw_projeto_id is not None and raw_projeto_id in visible_board_ids)
        else None
    )
    return PerfilPresencaRead(
        estado=raw_estado,
        atividade=raw_atividade,
        projeto_id=projeto_id,
        ativo=True,
    )


async def _build_projetos(
    session: AsyncSession,
    target_id: uuid.UUID,
    boards: list[Board],
    roles: dict[uuid.UUID, str],
) -> list[PerfilProjetoRead]:
    if not boards:
        return []
    board_ids = [board.id for board in boards]
    rows = await session.execute(
        select(
            BoardColumn.board_id,
            BoardColumn.status,
            func.count(Task.id),
        )
        .join(Task, Task.column_id == BoardColumn.id)
        .where(BoardColumn.board_id.in_(board_ids))
        .group_by(BoardColumn.board_id, BoardColumn.status)
    )
    total_by_board: dict[uuid.UUID, int] = {}
    done_by_board: dict[uuid.UUID, int] = {}
    for board_id, col_status, count in rows.all():
        total_by_board[board_id] = total_by_board.get(board_id, 0) + int(count)
        if col_status == BoardColumnStatus.DONE.value:
            done_by_board[board_id] = done_by_board.get(board_id, 0) + int(count)

    projetos: list[PerfilProjetoRead] = []
    for board in boards:
        task_count = total_by_board.get(board.id, 0)
        done_count = done_by_board.get(board.id, 0)
        progress = round((done_count / task_count) * 100) if task_count > 0 else 0
        projetos.append(
            PerfilProjetoRead(
                id=board.id,
                title=board.title,
                description=board.description,
                role=roles.get(board.id, BoardRole.MEMBER.value),
                state=board.estado,
                progress=progress,
                task_count=task_count,
                done_count=done_count,
                is_lancado=board.owner_id == target_id,
            )
        )
    return projetos


async def _build_resumo_tempo(
    session: AsyncSession,
    target_id: uuid.UUID,
    visible_board_ids: list[uuid.UUID],
) -> PerfilTempoResumoRead:
    if not visible_board_ids:
        return PerfilTempoResumoRead(ponto_seconds=0, companion_seconds=0)

    entries = list(
        await session.scalars(
            select(TimeEntry).where(
                TimeEntry.user_id == target_id,
                TimeEntry.board_id.in_(visible_board_ids),
            )
        )
    )
    ponto_seconds = sum(
        recorded_duration_seconds(entry.started_at, entry.ended_at, entry.duration_seconds)
        for entry in entries
    )

    sessions = list(
        await session.scalars(
            select(WorkSession).where(
                WorkSession.user_id == target_id,
                WorkSession.board_id.in_(visible_board_ids),
            )
        )
    )
    now = datetime.now(UTC)
    companion_seconds = sum(
        elapsed_seconds(ws.started_at, now)
        if ws.ended_at is None
        else recorded_duration_seconds(ws.started_at, ws.ended_at, ws.duration_seconds)
        for ws in sessions
    )
    return PerfilTempoResumoRead(
        ponto_seconds=ponto_seconds,
        companion_seconds=companion_seconds,
    )


async def _build_atividade_recente(
    session: AsyncSession,
    target: User,
    visible_board_ids: list[uuid.UUID],
    board_titles: dict[uuid.UUID, str],
    limit: int,
) -> list[PerfilAtividadeItemRead]:
    if not visible_board_ids:
        return []

    actor = PerfilAtividadeActorRead(id=target.id, nome=target.nome or None)
    items: list[PerfilAtividadeItemRead] = []

    task_ids_in_boards = (
        select(Task.id)
        .join(BoardColumn, BoardColumn.id == Task.column_id)
        .where(BoardColumn.board_id.in_(visible_board_ids))
    )
    logs = list(
        await session.scalars(
            select(TaskAuditLog)
            .where(
                TaskAuditLog.user_id == target.id,
                TaskAuditLog.task_id.in_(task_ids_in_boards),
            )
            .order_by(TaskAuditLog.created_at.desc())
            .limit(limit)
        )
    )
    if logs:
        task_ids = {log.task_id for log in logs if log.task_id is not None}
        tasks = {
            task.id: task
            for task in await session.scalars(select(Task).where(Task.id.in_(task_ids)))
        }
        column_ids = {task.column_id for task in tasks.values()}
        columns = (
            {
                col.id: col
                for col in await session.scalars(
                    select(BoardColumn).where(BoardColumn.id.in_(column_ids))
                )
            }
            if column_ids
            else {}
        )
        for log in logs:
            task = tasks.get(log.task_id) if log.task_id is not None else None
            column = columns.get(task.column_id) if task is not None else None
            board_id = column.board_id if column is not None else None
            items.append(
                PerfilAtividadeItemRead(
                    id=f"projeto:{log.id}",
                    source="projeto",
                    action=log.action.lower(),
                    board_id=board_id,
                    board_title=board_titles.get(board_id) if board_id is not None else None,
                    task_id=log.task_id,
                    task_title=task.title if task is not None else log.task_title,
                    actor=actor,
                    detail=log.changes,
                    created_at=log.created_at,
                )
            )

    entries = list(
        await session.scalars(
            select(TimeEntry)
            .where(
                TimeEntry.user_id == target.id,
                TimeEntry.board_id.in_(visible_board_ids),
            )
            .order_by(TimeEntry.started_at.desc())
            .limit(limit)
        )
    )
    for entry in entries:
        items.append(
            PerfilAtividadeItemRead(
                id=f"ponto:{entry.id}",
                source="ponto",
                action="entry",
                board_id=entry.board_id,
                board_title=board_titles.get(entry.board_id),
                task_id=None,
                task_title=None,
                actor=actor,
                detail=None,
                duration_seconds=recorded_duration_seconds(
                    entry.started_at, entry.ended_at, entry.duration_seconds
                ),
                created_at=entry.started_at,
            )
        )

    now = datetime.now(UTC)
    work_sessions = list(
        await session.scalars(
            select(WorkSession)
            .where(
                WorkSession.user_id == target.id,
                WorkSession.board_id.in_(visible_board_ids),
            )
            .order_by(WorkSession.started_at.desc())
            .limit(limit)
        )
    )
    for ws in work_sessions:
        duration = (
            elapsed_seconds(ws.started_at, now)
            if ws.ended_at is None
            else recorded_duration_seconds(ws.started_at, ws.ended_at, ws.duration_seconds)
        )
        items.append(
            PerfilAtividadeItemRead(
                id=f"companion:{ws.id}",
                source="companion",
                action="session",
                board_id=ws.board_id,
                board_title=board_titles.get(ws.board_id),
                task_id=ws.task_id,
                task_title=ws.task_title,
                actor=actor,
                detail=None,
                duration_seconds=duration,
                created_at=ws.started_at,
            )
        )

    items.sort(key=lambda item: _sort_key(item.created_at), reverse=True)
    return items[:limit]


async def _build_cosmeticos_equipados(
    session: AsyncSession, user_id: uuid.UUID
) -> EquipamentosRead:
    equipped = await loja_manager.get_equipped_map(session, user_id)
    return EquipamentosRead(**equipped)


async def _build_badges_context(
    session: AsyncSession, user_id: uuid.UUID
) -> tuple[list[UserBadgeRead], list[UserBadgeRead], int]:
    from backend.domains.badges.manager import badge_manager

    raw_badges = await badge_manager.list_user_badges(session, user_id)
    badges = [item.model_copy(update={"user": None}) for item in raw_badges]
    destaque = [item for item in badges if item.is_pinned][:MAX_PINNED_BADGES]
    return badges, destaque, len(badges)


async def _visible_boards_for_viewer(
    session: AsyncSession, viewer: User, target: User, is_self: bool
) -> list[Board]:
    target_boards, _ = await _target_boards(session, target.id)
    if is_self or viewer.is_superuser:
        return target_boards
    viewer_board_ids = await _accessible_board_ids(session, viewer)
    return [board for board in target_boards if board.id in viewer_board_ids]


async def get_hover_card(
    session: AsyncSession,
    viewer: User,
    target_id: uuid.UUID,
) -> HoverCardRead:
    """Card de Perfil leve: sem e-mail e com Presença respeitando privacidade."""
    target = await session.scalar(
        select(User).where(User.id == target_id, User.is_active.is_(True))
    )
    if target is None:
        raise NotFoundError("Usuário não encontrado")

    is_self = viewer.id == target.id
    if is_self:
        vinculo = PerfilVinculoRead(seguindo=False, me_segue=False, colegas=False)
    else:
        estado = await conexao_manager.estado(session, viewer, target)
        vinculo = PerfilVinculoRead(
            seguindo=estado.seguindo,
            me_segue=estado.me_segue,
            colegas=estado.colegas,
        )

    seguindo_count = int(
        await session.scalar(
            select(func.count(Conexao.id)).where(Conexao.seguidor_id == target.id)
        )
        or 0
    )
    seguidores_count = int(
        await session.scalar(
            select(func.count(Conexao.id)).where(Conexao.seguido_id == target.id)
        )
        or 0
    )

    visible_boards = await _visible_boards_for_viewer(session, viewer, target, is_self)
    presenca = await _build_presenca(
        session,
        viewer,
        target,
        vinculo,
        {board.id for board in visible_boards},
    )
    cosmeticos = await _build_cosmeticos_equipados(session, target.id)
    _, badges_destaque, total_badges = await _build_badges_context(session, target.id)
    papel = PapelConta(target.papel_conta) if target.papel_conta else PapelConta.DESENVOLVEDOR

    return HoverCardRead(
        id=target.id,
        nome=target.nome or "",
        papel_conta=papel,
        presenca=presenca,
        cosmeticos_equipados=cosmeticos,
        badges_destaque=badges_destaque,
        total_badges=total_badges,
        contadores=HoverCardContadoresRead(
            seguindo=seguindo_count,
            seguidores=seguidores_count,
        ),
        vinculo=vinculo,
    )


async def get_perfil_publico(
    session: AsyncSession,
    viewer: User,
    target_id: uuid.UUID,
    limit_atividade: int = _DEFAULT_ATIVIDADE_LIMIT,
) -> PerfilPublicoRead:
    """Retorna o Currículo Vivo público autenticado sem nunca expor ``email``."""
    target = await session.scalar(
        select(User).where(User.id == target_id, User.is_active.is_(True))
    )
    if target is None:
        raise NotFoundError("Usuário não encontrado")

    is_self = viewer.id == target.id
    if is_self:
        vinculo = PerfilVinculoRead(seguindo=False, me_segue=False, colegas=False)
    else:
        estado = await conexao_manager.estado(session, viewer, target)
        vinculo = PerfilVinculoRead(
            seguindo=estado.seguindo,
            me_segue=estado.me_segue,
            colegas=estado.colegas,
        )

    seguindo_count = int(
        await session.scalar(
            select(func.count(Conexao.id)).where(Conexao.seguidor_id == target.id)
        )
        or 0
    )
    seguidores_count = int(
        await session.scalar(
            select(func.count(Conexao.id)).where(Conexao.seguido_id == target.id)
        )
        or 0
    )

    target_boards, target_roles = await _target_boards(session, target.id)
    if is_self or viewer.is_superuser:
        visible_boards = target_boards
    else:
        viewer_board_ids = await _accessible_board_ids(session, viewer)
        visible_boards = [b for b in target_boards if b.id in viewer_board_ids]

    visible_board_ids = [b.id for b in visible_boards]
    visible_board_id_set = set(visible_board_ids)
    board_titles = {b.id: b.title for b in visible_boards}

    entregas_concluidas = 0
    if visible_board_ids:
        entregas_concluidas = int(
            await session.scalar(
                select(func.count(Task.id))
                .join(BoardColumn, BoardColumn.id == Task.column_id)
                .where(
                    Task.assignee_id == target.id,
                    BoardColumn.board_id.in_(visible_board_ids),
                    BoardColumn.status == BoardColumnStatus.DONE.value,
                )
            )
            or 0
        )

    projetos = await _build_projetos(session, target.id, visible_boards, target_roles)
    presenca = await _build_presenca(session, viewer, target, vinculo, visible_board_id_set)
    resumo_tempo = await _build_resumo_tempo(session, target.id, visible_board_ids)
    atividade_recente = await _build_atividade_recente(
        session, target, visible_board_ids, board_titles, limit_atividade
    )

    badges, badges_destaque, _ = await _build_badges_context(session, target.id)
    cosmeticos = await _build_cosmeticos_equipados(session, target.id)

    papel = PapelConta(target.papel_conta) if target.papel_conta else PapelConta.DESENVOLVEDOR

    return PerfilPublicoRead(
        id=target.id,
        nome=target.nome or "",
        papel_conta=papel,
        created_at=as_utc(target.created_at),
        presenca=presenca,
        contadores=PerfilContadoresRead(
            seguindo=seguindo_count,
            seguidores=seguidores_count,
            projetos=len(projetos),
            entregas_concluidas=entregas_concluidas,
        ),
        vinculo=vinculo,
        projetos=projetos,
        badges=badges,
        badges_destaque=badges_destaque,
        cosmeticos_equipados=cosmeticos,
        resumo_tempo=resumo_tempo,
        atividade_recente=atividade_recente,
    )
