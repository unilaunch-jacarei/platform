from __future__ import annotations

import hashlib
import json
import uuid
from base64 import urlsafe_b64decode, urlsafe_b64encode
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.config import Settings
from backend.domains.boards.dependencies import get_user_board_role, has_board_role
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
    BoardRole,
    Task,
)
from backend.domains.companion.media import InvalidImageError, inspect_image
from backend.domains.companion.models import Screenshot, WorkSession
from backend.domains.companion.schemas import (
    BoardMemberHoursRead,
    BoardScreenshotsRead,
    BoardWorkHoursRead,
    CompanionProjectRead,
    CompanionTaskRead,
    CompanionUserRead,
    ScreenshotRead,
    ScreenshotTaskGroupRead,
    WorkHoursSummaryRead,
    WorkHourTotalRead,
    WorkSessionHistoryRead,
    WorkSessionPage,
    WorkSessionRead,
)
from backend.domains.companion.storage import ScreenshotStorage
from backend.domains.usuarios.models import User
from backend.durations import as_utc, elapsed_seconds, recorded_duration_seconds
from backend.error import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    UnprocessableEntityError,
)

_CAPTURE_CLOCK_TOLERANCE = timedelta(minutes=1)
SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def _sao_paulo_bound(value: datetime | None) -> datetime | None:
    """Interpreta um limite sem fuso em São Paulo e devolve sempre UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=SAO_PAULO).astimezone(UTC)
    return value.astimezone(UTC)


def _encode_session_cursor(ended_at: datetime, session_id: uuid.UUID) -> str:
    """Serializa a posição (fim, id) da última sessão da página em UTC."""
    normalized = as_utc(ended_at)
    assert normalized is not None
    payload = json.dumps({"e": normalized.isoformat(), "i": str(session_id)}, separators=(",", ":"))
    return urlsafe_b64encode(payload.encode()).decode()


def _decode_session_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    """Recupera a posição da página anterior a partir do cursor opaco."""
    try:
        payload = json.loads(urlsafe_b64decode(cursor.encode()))
        ended_at = as_utc(datetime.fromisoformat(payload["e"]))
        assert ended_at is not None
        return ended_at, uuid.UUID(payload["i"])
    except (ValueError, KeyError, TypeError):
        raise UnprocessableEntityError("Cursor de paginação inválido") from None


class CompanionManager:
    """Regras de negócio do aplicativo desktop e do painel do cliente."""

    # --- Projetos e tarefas do desenvolvedor ---

    async def list_projects(self, session: AsyncSession, user: User) -> list[CompanionProjectRead]:
        conditions = [or_(Board.owner_id == user.id, BoardMember.user_id == user.id)]
        if user.is_superuser:
            conditions = [Board.id.is_not(None)]

        statement = (
            select(Board, BoardMember.role, func.count(Task.id))
            .outerjoin(
                BoardMember,
                and_(
                    BoardMember.board_id == Board.id,
                    BoardMember.user_id == user.id,
                ),
            )
            .outerjoin(BoardColumn, BoardColumn.board_id == Board.id)
            .outerjoin(
                Task,
                and_(
                    Task.column_id == BoardColumn.id,
                    Task.assignee_id == user.id,
                    BoardColumn.status == BoardColumnStatus.IN_PROGRESS,
                ),
            )
            .where(*conditions)
            .group_by(Board.id, BoardMember.role)
            .order_by(Board.created_at.desc())
        )

        rows = (await session.execute(statement)).all()
        projects: list[CompanionProjectRead] = []
        for board, member_role, count in rows:
            if board.owner_id == user.id:
                role = BoardRole.OWNER
            elif member_role:
                role = BoardRole(member_role)
            else:
                role = BoardRole.OWNER if user.is_superuser else BoardRole.VIEWER
            projects.append(
                CompanionProjectRead(
                    id=board.id,
                    title=board.title,
                    description=board.description,
                    role=role,
                    in_progress_task_count=count,
                )
            )
        return projects

    async def list_in_progress_tasks(
        self, session: AsyncSession, user: User
    ) -> list[CompanionTaskRead]:
        member_exists = (
            select(BoardMember.id)
            .where(
                BoardMember.board_id == Board.id,
                BoardMember.user_id == user.id,
            )
            .exists()
        )
        access = or_(Board.owner_id == user.id, member_exists)

        statement = (
            select(Task, Board, BoardColumn)
            .join(BoardColumn, Task.column_id == BoardColumn.id)
            .join(Board, BoardColumn.board_id == Board.id)
            .where(Task.assignee_id == user.id)
            .where(BoardColumn.status == BoardColumnStatus.IN_PROGRESS)
            .order_by(Board.title, BoardColumn.position, Task.position, Task.created_at)
        )
        if not user.is_superuser:
            statement = statement.where(access)

        rows = (await session.execute(statement)).all()
        return [
            CompanionTaskRead(
                id=task.id,
                board_id=board.id,
                board_title=board.title,
                column_id=column.id,
                column_name=column.name,
                title=task.title,
                description=task.description,
                priority=task.priority,
                due_date=task.due_date,
                updated_at=task.updated_at,
            )
            for task, board, column in rows
        ]

    # --- Sessões de trabalho ---

    async def start_session(
        self, session: AsyncSession, user: User, task_id: uuid.UUID, settings: Settings
    ) -> WorkSessionRead:
        row = (
            await session.execute(
                select(Task, BoardColumn, Board)
                .join(BoardColumn, Task.column_id == BoardColumn.id)
                .join(Board, BoardColumn.board_id == Board.id)
                .where(Task.id == task_id)
            )
        ).one_or_none()
        if row is None:
            raise NotFoundError("Tarefa não encontrada")

        task, column, board = row
        role = await get_user_board_role(session, board.id, user)
        if role is None:
            raise ForbiddenError("Você não é membro deste quadro")
        if not has_board_role(role, BoardRole.MEMBER):
            raise ForbiddenError("Você não possui permissão para trabalhar neste quadro")
        if task.assignee_id != user.id:
            raise ForbiddenError("A tarefa não está atribuída a você")
        if column.status != BoardColumnStatus.IN_PROGRESS:
            raise ConflictError("A tarefa não está em andamento")

        now = datetime.now(UTC)
        await self._close_stale_sessions(session, user.id, now, settings)

        active = await self._get_active_session(session, user.id)
        if active is not None:
            if active.task_id == task_id:
                return await self._to_session_read(session, active)
            raise ConflictError("Você já possui um trabalho em andamento")

        work_session = WorkSession(
            task_id=task.id,
            board_id=board.id,
            user_id=user.id,
            task_title=task.title,
            started_at=now,
            last_heartbeat_at=now,
            duration_seconds=0,
        )
        session.add(work_session)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            active = await self._get_active_session(session, user.id)
            if active is not None and active.task_id == task_id:
                return await self._to_session_read(session, active)
            raise ConflictError("Você já possui um trabalho em andamento") from None

        await session.refresh(work_session)
        return await self._to_session_read(session, work_session)

    async def get_active_session(
        self, session: AsyncSession, user: User, settings: Settings
    ) -> WorkSessionRead | None:
        await self._close_stale_sessions(session, user.id, datetime.now(UTC), settings)
        active = await self._get_active_session(session, user.id)
        if active is None:
            return None
        return await self._to_session_read(session, active)

    async def heartbeat(
        self,
        session: AsyncSession,
        user: User,
        session_id: uuid.UUID,
        settings: Settings,
    ) -> WorkSessionRead:
        work_session = await self._get_user_session(session, user.id, session_id)
        if work_session.ended_at is not None:
            return await self._to_session_read(session, work_session)

        now = datetime.now(UTC)
        last_signal = as_utc(work_session.last_heartbeat_at) or now
        if now - last_signal > self._stale_delta(settings):
            work_session.ended_at = last_signal
            work_session.duration_seconds = elapsed_seconds(work_session.started_at, last_signal)
        else:
            work_session.last_heartbeat_at = now
            work_session.duration_seconds = elapsed_seconds(work_session.started_at, now)

        await session.commit()
        await session.refresh(work_session)
        return await self._to_session_read(session, work_session)

    async def stop_session(
        self,
        session: AsyncSession,
        user: User,
        session_id: uuid.UUID,
        settings: Settings,
    ) -> WorkSessionRead:
        work_session = await self._get_user_session(session, user.id, session_id)
        if work_session.ended_at is not None:
            return await self._to_session_read(session, work_session)

        now = datetime.now(UTC)
        last_signal = as_utc(work_session.last_heartbeat_at) or now
        ended_at = last_signal if now - last_signal > self._stale_delta(settings) else now
        work_session.ended_at = ended_at
        work_session.duration_seconds = elapsed_seconds(work_session.started_at, ended_at)
        await session.commit()
        await session.refresh(work_session)
        return await self._to_session_read(session, work_session)

    # --- Consolidação de horas ---

    async def user_hours(
        self,
        session: AsyncSession,
        user: User,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        board_id: uuid.UUID | None = None,
    ) -> list[WorkHourTotalRead]:
        """Soma as sessões encerradas do usuário por projeto."""
        statement = (
            select(
                WorkSession.board_id,
                Board.title,
                func.coalesce(func.sum(WorkSession.duration_seconds), 0),
                func.count(WorkSession.id),
                func.max(WorkSession.ended_at),
            )
            .join(Board, Board.id == WorkSession.board_id)
            .where(
                WorkSession.user_id == user.id,
                WorkSession.ended_at.is_not(None),
            )
            .group_by(WorkSession.board_id, Board.title)
            .order_by(func.max(WorkSession.ended_at).desc())
        )
        start_utc = _sao_paulo_bound(start)
        end_utc = _sao_paulo_bound(end)
        if start_utc is not None:
            statement = statement.where(WorkSession.ended_at >= start_utc)
        if end_utc is not None:
            statement = statement.where(WorkSession.ended_at < end_utc)
        if board_id is not None:
            statement = statement.where(WorkSession.board_id == board_id)

        rows = (await session.execute(statement)).all()

        return [
            WorkHourTotalRead(
                board_id=board_id,
                board_title=board_title,
                total_duration_seconds=int(total or 0),
                sessions_count=int(count),
                last_session_at=as_utc(last_session_at),
            )
            for board_id, board_title, total, count, last_session_at in rows
        ]

    async def hours_summary(
        self,
        session: AsyncSession,
        user: User,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        board_id: uuid.UUID | None = None,
    ) -> WorkHoursSummaryRead:
        """Soma as sessões encerradas do usuário e separa os totais por projeto."""
        if board_id is not None and not await self._can_view_board(session, user, board_id):
            return WorkHoursSummaryRead(total_duration_seconds=0, sessions_count=0)
        projects = await self.user_hours(session, user, start=start, end=end, board_id=board_id)
        return WorkHoursSummaryRead(
            total_duration_seconds=sum(project.total_duration_seconds for project in projects),
            sessions_count=sum(project.sessions_count for project in projects),
            projects=projects,
        )

    async def list_sessions(
        self,
        session: AsyncSession,
        user: User,
        *,
        limit: int = 20,
        cursor: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        board_id: uuid.UUID | None = None,
    ) -> WorkSessionPage:
        """Lista as sessões encerradas do usuário, da mais recente para a mais antiga."""
        if board_id is not None and not await self._can_view_board(session, user, board_id):
            return WorkSessionPage()

        statement = (
            select(WorkSession, Board.title)
            .join(Board, Board.id == WorkSession.board_id)
            .where(
                WorkSession.user_id == user.id,
                WorkSession.ended_at.is_not(None),
            )
            .order_by(WorkSession.ended_at.desc(), WorkSession.id.desc())
        )
        start_utc = _sao_paulo_bound(start)
        end_utc = _sao_paulo_bound(end)
        if start_utc is not None:
            statement = statement.where(WorkSession.ended_at >= start_utc)
        if end_utc is not None:
            statement = statement.where(WorkSession.ended_at < end_utc)
        if board_id is not None:
            statement = statement.where(WorkSession.board_id == board_id)
        if cursor is not None:
            cursor_ended_at, cursor_id = _decode_session_cursor(cursor)
            statement = statement.where(
                tuple_(WorkSession.ended_at, WorkSession.id) < (cursor_ended_at, cursor_id)
            )

        rows = (await session.execute(statement.limit(limit + 1))).all()
        has_more = len(rows) > limit
        page_rows = rows[:limit]
        items = [
            WorkSessionHistoryRead(
                id=work_session.id,
                task_id=work_session.task_id,
                task_title=work_session.task_title,
                board_id=work_session.board_id,
                board_title=board_title,
                started_at=work_session.started_at,
                ended_at=work_session.ended_at,
                duration_seconds=self._session_duration(work_session),
            )
            for work_session, board_title in page_rows
        ]
        next_cursor = None
        if has_more and page_rows:
            last_session = page_rows[-1][0]
            next_cursor = _encode_session_cursor(last_session.ended_at, last_session.id)

        return WorkSessionPage(items=items, next_cursor=next_cursor, has_more=has_more)

    async def board_hours(
        self, session: AsyncSession, user: User, board_id: uuid.UUID
    ) -> BoardWorkHoursRead:
        """Consolida as horas do projeto por membro (owner/admin)."""
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Quadro não encontrado")

        role = await get_user_board_role(session, board.id, user)
        if not has_board_role(role, BoardRole.ADMIN):
            raise ForbiddenError("Você não possui permissão para ver as horas deste projeto")

        rows = (
            await session.execute(
                select(
                    WorkSession.user_id,
                    User.email,
                    User.nome,
                    func.coalesce(func.sum(WorkSession.duration_seconds), 0),
                    func.count(WorkSession.id),
                )
                .join(User, User.id == WorkSession.user_id)
                .where(
                    WorkSession.board_id == board_id,
                    WorkSession.ended_at.is_not(None),
                )
                .group_by(WorkSession.user_id, User.email, User.nome)
                .order_by(func.sum(WorkSession.duration_seconds).desc())
            )
        ).all()

        members = [
            BoardMemberHoursRead(
                user=CompanionUserRead(id=user_id, email=email, nome=nome),
                total_duration_seconds=int(total or 0),
                sessions_count=int(count),
            )
            for user_id, email, nome, total, count in rows
        ]
        return BoardWorkHoursRead(
            board_id=board.id,
            board_title=board.title,
            total_duration_seconds=sum(member.total_duration_seconds for member in members),
            members=members,
        )

    # --- Capturas de tela ---

    async def store_screenshot(
        self,
        session: AsyncSession,
        user: User,
        session_id: uuid.UUID,
        storage: ScreenshotStorage,
        settings: Settings,
        *,
        raw: bytes,
        client_capture_id: uuid.UUID,
        captured_at: datetime,
        monitor_label: str | None,
    ) -> ScreenshotRead:
        work_session = await self._get_user_session(session, user.id, session_id)

        normalized_capture = as_utc(captured_at)
        if normalized_capture is None or captured_at.tzinfo is None:
            raise BadRequestError("captured_at deve conter fuso horário")

        started_at = as_utc(work_session.started_at)
        ended_at = as_utc(work_session.ended_at)
        now = datetime.now(UTC)
        if started_at is None or normalized_capture < started_at - _CAPTURE_CLOCK_TOLERANCE:
            raise BadRequestError("A captura é anterior ao início da sessão")
        if normalized_capture > now + _CAPTURE_CLOCK_TOLERANCE:
            raise BadRequestError("A captura está no futuro")
        if ended_at is not None and normalized_capture > ended_at + _CAPTURE_CLOCK_TOLERANCE:
            raise BadRequestError("A captura é posterior ao fim da sessão")

        if len(raw) > settings.screenshot_max_bytes:
            raise PayloadTooLargeError("A captura excede o tamanho máximo permitido")

        existing = await self._get_by_capture_id(session, client_capture_id)
        if existing is not None:
            if existing.work_session_id != work_session.id:
                raise ConflictError("Identificador de captura já utilizado")
            return ScreenshotRead.model_validate(existing)

        try:
            content_type, width, height = inspect_image(raw)
        except InvalidImageError as exc:
            raise BadRequestError(str(exc)) from exc

        storage_key = str(uuid.uuid4())
        storage.save(storage_key, raw)

        screenshot = Screenshot(
            work_session_id=work_session.id,
            board_id=work_session.board_id,
            task_id=work_session.task_id,
            user_id=user.id,
            client_capture_id=client_capture_id,
            task_title=work_session.task_title,
            storage_key=storage_key,
            content_type=content_type,
            size_bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(),
            width=width,
            height=height,
            monitor_label=(monitor_label or "")[:100] or None,
            captured_at=normalized_capture,
        )
        session.add(screenshot)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            storage.delete(storage_key)
            existing = await self._get_by_capture_id(session, client_capture_id)
            if existing is not None and existing.work_session_id == work_session.id:
                return ScreenshotRead.model_validate(existing)
            raise ConflictError("Não foi possível registrar a captura") from None
        except Exception:
            await session.rollback()
            storage.delete(storage_key)
            raise

        reloaded = await self._get_screenshot(session, screenshot.id)
        if reloaded is None:
            raise NotFoundError("Captura não encontrada")
        return ScreenshotRead.model_validate(reloaded)

    async def get_screenshot_content(
        self,
        session: AsyncSession,
        user: User,
        screenshot_id: uuid.UUID,
        storage: ScreenshotStorage,
    ) -> tuple[bytes, str, str]:
        screenshot = await self._get_screenshot(session, screenshot_id)
        if screenshot is None:
            raise NotFoundError("Captura não encontrada")

        role = await get_user_board_role(session, screenshot.board_id, user)
        if not has_board_role(role, BoardRole.VIEWER):
            raise ForbiddenError("Você não possui acesso a este quadro")

        payload = storage.read(screenshot.storage_key)
        return payload, screenshot.content_type, str(screenshot.id)

    async def board_screenshots(
        self, session: AsyncSession, user: User, board_id: uuid.UUID
    ) -> BoardScreenshotsRead:
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Quadro não encontrado")

        role = await get_user_board_role(session, board.id, user)
        if not has_board_role(role, BoardRole.VIEWER):
            raise ForbiddenError("Você não possui acesso a este quadro")

        screenshots = list(
            await session.scalars(
                select(Screenshot)
                .where(Screenshot.board_id == board_id)
                .options(
                    selectinload(Screenshot.user),
                    selectinload(Screenshot.work_session),
                )
                .order_by(Screenshot.captured_at.desc())
            )
        )

        task_ids = {item.task_id for item in screenshots if item.task_id is not None}
        tasks: dict[uuid.UUID, Task] = {}
        if task_ids:
            loaded_tasks = await session.scalars(
                select(Task)
                .where(Task.id.in_(task_ids))
                .options(selectinload(Task.column), selectinload(Task.assignee))
            )
            tasks = {task.id: task for task in loaded_tasks}

        groups: dict[tuple[uuid.UUID | None, str], ScreenshotTaskGroupRead] = {}
        session_durations: dict[tuple[uuid.UUID | None, str], dict[uuid.UUID, int]] = {}

        for screenshot in screenshots:
            current_task = tasks.get(screenshot.task_id) if screenshot.task_id else None
            task_title = (
                current_task.title
                if current_task is not None
                else (screenshot.task_title or "Tarefa removida")
            )
            key = (screenshot.task_id, task_title)
            group = groups.get(key)
            if group is None:
                assignee = None
                if current_task is not None and current_task.assignee is not None:
                    assignee = CompanionUserRead.model_validate(current_task.assignee)
                group = ScreenshotTaskGroupRead(
                    task_id=screenshot.task_id,
                    task_title=task_title,
                    column_name=(
                        current_task.column.name
                        if current_task is not None and current_task.column is not None
                        else None
                    ),
                    assignee=assignee,
                    total_duration_seconds=0,
                    screenshots=[],
                )
                groups[key] = group
                session_durations[key] = {}

            group.screenshots.append(ScreenshotRead.model_validate(screenshot))
            work_session = screenshot.work_session
            session_durations[key][work_session.id] = self._session_duration(work_session)

        for key, group in groups.items():
            group.total_duration_seconds = sum(session_durations[key].values())

        return BoardScreenshotsRead(
            board_id=board.id,
            board_title=board.title,
            total_screenshots=len(screenshots),
            tasks=list(groups.values()),
        )

    # --- Helpers ---

    def _stale_delta(self, settings: Settings) -> timedelta:
        return timedelta(seconds=settings.work_session_stale_seconds)

    async def _close_stale_sessions(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        now: datetime,
        settings: Settings,
    ) -> None:
        active_sessions = list(
            await session.scalars(
                select(WorkSession).where(
                    WorkSession.user_id == user_id,
                    WorkSession.ended_at.is_(None),
                )
            )
        )
        changed = False
        for work_session in active_sessions:
            last_signal = as_utc(work_session.last_heartbeat_at) or now
            if now - last_signal <= self._stale_delta(settings):
                continue
            work_session.ended_at = last_signal
            work_session.duration_seconds = elapsed_seconds(work_session.started_at, last_signal)
            changed = True

        if changed:
            await session.commit()

    async def _can_view_board(self, session: AsyncSession, user: User, board_id: uuid.UUID) -> bool:
        """Indica se o quadro existe e é acessível, sem revelar qual falhou."""
        if user.is_superuser:
            return True
        member_exists = (
            select(BoardMember.id)
            .where(
                BoardMember.board_id == Board.id,
                BoardMember.user_id == user.id,
            )
            .exists()
        )
        accessible = await session.scalar(
            select(Board.id).where(
                Board.id == board_id,
                or_(Board.owner_id == user.id, member_exists),
            )
        )
        return accessible is not None

    async def _get_active_session(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> WorkSession | None:
        return await session.scalar(
            select(WorkSession)
            .where(
                WorkSession.user_id == user_id,
                WorkSession.ended_at.is_(None),
            )
            .order_by(WorkSession.started_at.desc())
        )

    async def _get_user_session(
        self, session: AsyncSession, user_id: uuid.UUID, session_id: uuid.UUID
    ) -> WorkSession:
        work_session = await session.scalar(
            select(WorkSession).where(
                WorkSession.id == session_id,
                WorkSession.user_id == user_id,
            )
        )
        if work_session is None:
            raise NotFoundError("Sessão de trabalho não encontrada")
        return work_session

    async def _to_session_read(
        self, session: AsyncSession, work_session: WorkSession
    ) -> WorkSessionRead:
        board_title = await session.scalar(
            select(Board.title).where(Board.id == work_session.board_id)
        )
        return WorkSessionRead(
            id=work_session.id,
            task_id=work_session.task_id,
            board_id=work_session.board_id,
            board_title=board_title,
            task_title=work_session.task_title,
            started_at=work_session.started_at,
            last_heartbeat_at=work_session.last_heartbeat_at,
            ended_at=work_session.ended_at,
            duration_seconds=self._session_duration(work_session),
            status="active" if work_session.ended_at is None else "finished",
        )

    def _session_duration(self, work_session: WorkSession) -> int:
        return recorded_duration_seconds(
            work_session.started_at,
            work_session.ended_at,
            work_session.duration_seconds,
        )

    async def _get_by_capture_id(
        self, session: AsyncSession, client_capture_id: uuid.UUID
    ) -> Screenshot | None:
        return await session.scalar(
            select(Screenshot)
            .where(Screenshot.client_capture_id == client_capture_id)
            .options(selectinload(Screenshot.user))
        )

    async def _get_screenshot(
        self, session: AsyncSession, screenshot_id: uuid.UUID
    ) -> Screenshot | None:
        return await session.scalar(
            select(Screenshot)
            .where(Screenshot.id == screenshot_id)
            .options(selectinload(Screenshot.user))
        )


companion_manager = CompanionManager()
