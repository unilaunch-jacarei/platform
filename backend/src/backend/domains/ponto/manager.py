from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.boards.dependencies import get_user_board_role, has_board_role
from backend.domains.boards.models import Board, BoardRole
from backend.domains.ponto.models import TimeEntry
from backend.domains.ponto.schemas import BoardPontoTimeRead, TimeEntryListRead, TimeEntryRead
from backend.domains.usuarios.models import User
from backend.durations import elapsed_seconds, recorded_duration_seconds
from backend.error import ConflictError, ForbiddenError, NotFoundError

_DEFAULT_HISTORY_LIMIT = 50
_MAX_HISTORY_LIMIT = 200


class TimeEntryManager:
    """Regras de negócio da marcação de ponto pelo site."""

    async def start(self, session: AsyncSession, user: User, board_id: uuid.UUID) -> TimeEntryRead:
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Projeto não encontrado")

        role = await get_user_board_role(session, board.id, user)
        if role is None:
            raise ForbiddenError("Você não é membro deste projeto")
        if not has_board_role(role, BoardRole.MEMBER):
            raise ForbiddenError("Você não possui permissão para registrar ponto neste projeto")

        active = await self._get_open_entry(session, user.id)
        if active is not None:
            if active.board_id == board_id:
                return await self._to_read(session, active)
            raise ConflictError("Você já possui um registro de ponto em aberto")

        entry = TimeEntry(
            user_id=user.id,
            board_id=board.id,
            started_at=datetime.now(UTC),
            duration_seconds=0,
        )
        session.add(entry)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            active = await self._get_open_entry(session, user.id)
            if active is not None and active.board_id == board_id:
                return await self._to_read(session, active)
            raise ConflictError("Você já possui um registro de ponto em aberto") from None

        await session.refresh(entry)
        return await self._to_read(session, entry)

    async def close(self, session: AsyncSession, user: User, entry_id: uuid.UUID) -> TimeEntryRead:
        entry = await session.scalar(
            select(TimeEntry).where(
                TimeEntry.id == entry_id,
                TimeEntry.user_id == user.id,
            )
        )
        if entry is None:
            raise NotFoundError("Registro de ponto não encontrado")
        return await self._close_entry(session, entry)

    async def close_active(self, session: AsyncSession, user: User) -> TimeEntryRead:
        entry = await self._get_open_entry(session, user.id)
        if entry is None:
            raise NotFoundError("Nenhum registro de ponto em aberto")
        return await self._close_entry(session, entry)

    async def active(self, session: AsyncSession, user: User) -> TimeEntryRead | None:
        entry = await self._get_open_entry(session, user.id)
        if entry is None:
            return None
        return await self._to_read(session, entry)

    async def history(
        self,
        session: AsyncSession,
        user: User,
        limit: int = _DEFAULT_HISTORY_LIMIT,
    ) -> TimeEntryListRead:
        safe_limit = max(1, min(limit, _MAX_HISTORY_LIMIT))
        rows = (
            await session.execute(
                select(TimeEntry, Board.title)
                .join(Board, Board.id == TimeEntry.board_id)
                .where(TimeEntry.user_id == user.id)
                .order_by(TimeEntry.started_at.desc())
                .limit(safe_limit)
            )
        ).all()

        entries = [self._build_read(entry, board_title) for entry, board_title in rows]
        return TimeEntryListRead(
            entries=entries,
            total_duration_seconds=sum(entry.duration_seconds for entry in entries),
        )

    async def board_ponto_time(
        self, session: AsyncSession, user: User, board_id: uuid.UUID
    ) -> BoardPontoTimeRead:
        """Agrega o tempo do Ponto do Projeto (Métricas), fonte "ponto".

        Soma apenas ``time_entries.duration_seconds`` do Projeto (registros em
        aberto contam pelo tempo decorrido). Nunca soma o tempo do Companion
        (ADR 0001). Qualquer Membro do Projeto (viewer ou acima) pode ler.
        """
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Projeto não encontrado")

        role = await get_user_board_role(session, board.id, user)
        if not has_board_role(role, BoardRole.VIEWER):
            raise ForbiddenError("Você não possui acesso a este projeto")

        entries = list(
            await session.scalars(select(TimeEntry).where(TimeEntry.board_id == board_id))
        )
        total = sum(
            recorded_duration_seconds(entry.started_at, entry.ended_at, entry.duration_seconds)
            for entry in entries
        )
        return BoardPontoTimeRead(
            board_id=board.id,
            board_title=board.title,
            total_duration_seconds=total,
            entries_count=len(entries),
        )

    async def _close_entry(self, session: AsyncSession, entry: TimeEntry) -> TimeEntryRead:
        if entry.ended_at is not None:
            return await self._to_read(session, entry)

        ended_at = datetime.now(UTC)
        entry.ended_at = ended_at
        entry.duration_seconds = elapsed_seconds(entry.started_at, ended_at)
        await session.commit()
        await session.refresh(entry)
        return await self._to_read(session, entry)

    async def _get_open_entry(self, session: AsyncSession, user_id: uuid.UUID) -> TimeEntry | None:
        return await session.scalar(
            select(TimeEntry)
            .where(
                TimeEntry.user_id == user_id,
                TimeEntry.ended_at.is_(None),
            )
            .order_by(TimeEntry.started_at.desc())
        )

    async def _to_read(self, session: AsyncSession, entry: TimeEntry) -> TimeEntryRead:
        board_title = await session.scalar(select(Board.title).where(Board.id == entry.board_id))
        return self._build_read(entry, board_title)

    def _build_read(self, entry: TimeEntry, board_title: str | None) -> TimeEntryRead:
        return TimeEntryRead(
            id=entry.id,
            board_id=entry.board_id,
            board_title=board_title,
            started_at=entry.started_at,
            ended_at=entry.ended_at,
            duration_seconds=recorded_duration_seconds(
                entry.started_at, entry.ended_at, entry.duration_seconds
            ),
            status="open" if entry.ended_at is None else "closed",
        )


time_entry_manager = TimeEntryManager()
