from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.atividade.schemas import (
    ActivityActorRead,
    ActivityFeedRead,
    ActivityItemRead,
)
from backend.domains.boards.models import Board, BoardColumn, BoardMember, Task, TaskAuditLog
from backend.domains.companion.models import WorkSession
from backend.domains.ponto.models import TimeEntry
from backend.domains.usuarios.models import User
from backend.durations import as_utc, elapsed_seconds, recorded_duration_seconds

_DEFAULT_LIMIT = 30
_MAX_LIMIT = 100


@dataclass
class _TaskEvent:
    """Sinal de Tarefa (auditoria) com o estado atual da tarefa."""

    log: TaskAuditLog
    user: User | None
    task: Task | None
    board_id: uuid.UUID | None
    board_title: str | None


@dataclass
class _PontoEvent:
    entry: TimeEntry
    board_title: str | None
    user: User | None


@dataclass
class _CompanionEvent:
    work_session: WorkSession
    board_title: str | None
    user: User | None


class ActivityManager:
    """Monta o Feed de Atividade com sinais reais dos Projetos do participante.

    Não há tabela própria de Atividade: o feed agrega, em tempo de leitura, a
    auditoria de Tarefas (`projeto`), os registros de Ponto (`ponto`) e as
    sessões do Companion (`companion`). Ponto e Companion nunca são somados
    (ADR 0001) — cada sinal mantém a sua fonte rotulada.
    """

    async def feed(
        self,
        session: AsyncSession,
        user: User,
        limit: int = _DEFAULT_LIMIT,
    ) -> ActivityFeedRead:
        safe_limit = max(1, min(limit, _MAX_LIMIT))
        board_ids = await self._accessible_board_ids(session, user)
        if not board_ids:
            return ActivityFeedRead(items=[])

        task_events = await self._task_events(session, board_ids, safe_limit)
        ponto_events = await self._ponto_events(session, board_ids, safe_limit)
        companion_events = await self._companion_events(session, board_ids, safe_limit)

        items = [
            *[self._task_item(event) for event in task_events],
            *[self._ponto_item(event) for event in ponto_events],
            *[self._companion_item(event) for event in companion_events],
        ]
        items.sort(key=lambda item: _sort_key(item.created_at), reverse=True)
        return ActivityFeedRead(items=items[:safe_limit])

    async def _accessible_board_ids(self, session: AsyncSession, user: User) -> list[uuid.UUID]:
        if user.is_superuser:
            return list(await session.scalars(select(Board.id)))

        member_board_ids = select(BoardMember.board_id).where(BoardMember.user_id == user.id)
        statement = select(Board.id).where(
            or_(Board.owner_id == user.id, Board.id.in_(member_board_ids))
        )
        return list(await session.scalars(statement))

    async def _board_titles(
        self, session: AsyncSession, board_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        rows = await session.execute(select(Board.id, Board.title).where(Board.id.in_(board_ids)))
        return {board_id: title for board_id, title in rows.all()}

    async def _users(
        self, session: AsyncSession, user_ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, User]:
        if not user_ids:
            return {}
        return {
            user.id: user
            for user in await session.scalars(select(User).where(User.id.in_(user_ids)))
        }

    async def _task_events(
        self,
        session: AsyncSession,
        board_ids: list[uuid.UUID],
        limit: int,
    ) -> list[_TaskEvent]:
        task_ids_in_boards = (
            select(Task.id)
            .join(BoardColumn, BoardColumn.id == Task.column_id)
            .where(BoardColumn.board_id.in_(board_ids))
        )
        logs = list(
            await session.scalars(
                select(TaskAuditLog)
                .where(TaskAuditLog.task_id.in_(task_ids_in_boards))
                .order_by(TaskAuditLog.created_at.desc())
                .limit(limit)
            )
        )
        if not logs:
            return []

        task_ids = {log.task_id for log in logs if log.task_id is not None}
        tasks = {
            task.id: task
            for task in await session.scalars(
                select(Task)
                .where(Task.id.in_(task_ids))
                .join(BoardColumn, BoardColumn.id == Task.column_id)
                .where(BoardColumn.board_id.in_(board_ids))
            )
        }
        column_ids = {task.column_id for task in tasks.values()}
        columns = (
            {
                column.id: column
                for column in await session.scalars(
                    select(BoardColumn).where(BoardColumn.id.in_(column_ids))
                )
            }
            if column_ids
            else {}
        )
        boards = await self._board_titles(session, board_ids)
        users = await self._users(session, {log.user_id for log in logs})

        events: list[_TaskEvent] = []
        for log in logs:
            task = tasks.get(log.task_id) if log.task_id is not None else None
            column = columns.get(task.column_id) if task is not None else None
            board_id = column.board_id if column is not None else None
            events.append(
                _TaskEvent(
                    log=log,
                    user=users.get(log.user_id),
                    task=task,
                    board_id=board_id,
                    board_title=boards.get(board_id) if board_id is not None else None,
                )
            )
        return events

    async def _ponto_events(
        self,
        session: AsyncSession,
        board_ids: list[uuid.UUID],
        limit: int,
    ) -> list[_PontoEvent]:
        entries = list(
            await session.scalars(
                select(TimeEntry)
                .where(TimeEntry.board_id.in_(board_ids))
                .order_by(TimeEntry.started_at.desc())
                .limit(limit)
            )
        )
        if not entries:
            return []

        boards = await self._board_titles(session, board_ids)
        users = await self._users(session, {entry.user_id for entry in entries})
        return [
            _PontoEvent(
                entry=entry,
                board_title=boards.get(entry.board_id),
                user=users.get(entry.user_id),
            )
            for entry in entries
        ]

    async def _companion_events(
        self,
        session: AsyncSession,
        board_ids: list[uuid.UUID],
        limit: int,
    ) -> list[_CompanionEvent]:
        work_sessions = list(
            await session.scalars(
                select(WorkSession)
                .where(WorkSession.board_id.in_(board_ids))
                .order_by(WorkSession.started_at.desc())
                .limit(limit)
            )
        )
        if not work_sessions:
            return []

        boards = await self._board_titles(session, board_ids)
        users = await self._users(session, {session_.user_id for session_ in work_sessions})
        return [
            _CompanionEvent(
                work_session=work_session,
                board_title=boards.get(work_session.board_id),
                user=users.get(work_session.user_id),
            )
            for work_session in work_sessions
        ]

    def _task_item(self, event: _TaskEvent) -> ActivityItemRead:
        log = event.log
        task_title = event.task.title if event.task is not None else log.task_title
        return ActivityItemRead(
            id=f"projeto:{log.id}",
            source="projeto",
            action=log.action.lower(),
            board_id=event.board_id,
            board_title=event.board_title,
            task_id=log.task_id,
            task_title=task_title,
            actor=self._actor(event.user),
            detail=log.changes,
            created_at=log.created_at,
        )

    def _ponto_item(self, event: _PontoEvent) -> ActivityItemRead:
        entry = event.entry
        return ActivityItemRead(
            id=f"ponto:{entry.id}",
            source="ponto",
            action="entry",
            board_id=entry.board_id,
            board_title=event.board_title,
            task_id=None,
            task_title=None,
            actor=self._actor(event.user),
            detail=None,
            duration_seconds=recorded_duration_seconds(
                entry.started_at, entry.ended_at, entry.duration_seconds
            ),
            created_at=entry.started_at,
        )

    def _companion_item(self, event: _CompanionEvent) -> ActivityItemRead:
        work_session = event.work_session
        if work_session.ended_at is None:
            duration = elapsed_seconds(work_session.started_at, datetime.now(UTC))
        else:
            duration = recorded_duration_seconds(
                work_session.started_at,
                work_session.ended_at,
                work_session.duration_seconds,
            )
        return ActivityItemRead(
            id=f"companion:{work_session.id}",
            source="companion",
            action="session",
            board_id=work_session.board_id,
            board_title=event.board_title,
            task_id=work_session.task_id,
            task_title=work_session.task_title,
            actor=self._actor(event.user),
            detail=None,
            duration_seconds=duration,
            created_at=work_session.started_at,
        )

    def _actor(self, user: User | None) -> ActivityActorRead | None:
        if user is None:
            return None
        return ActivityActorRead(
            id=user.id,
            nome=user.nome or None,
            email=user.email,
            papel_conta=user.papel_conta or None,
        )


def _sort_key(value: datetime) -> datetime:
    normalized = as_utc(value)
    return normalized if normalized is not None else datetime.min.replace(tzinfo=UTC)


activity_manager = ActivityManager()
