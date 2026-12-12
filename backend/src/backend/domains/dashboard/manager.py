from __future__ import annotations

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.badges.models import Badge, UserBadge
from backend.domains.boards.dependencies import accessible_board_ids
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    Task,
    TaskAuditLog,
)
from backend.domains.companion.models import WorkSession
from backend.domains.dashboard.schemas import (
    DashboardSummary,
    RecentActivityItem,
    RecentActivityKind,
    RecentBadge,
    WeeklyActivityPoint,
)
from backend.domains.social.models import Post, PostAuthorType, PostVisibility
from backend.domains.usuarios.models import User
from backend.durations import as_utc

SAO_PAULO = ZoneInfo("America/Sao_Paulo")

DESCRIPTION_LIMIT = 120

TASK_ACTION_LABELS: dict[str, str] = {
    "CREATED": "Criou a tarefa",
    "UPDATED": "Atualizou a tarefa",
    "DELETED": "Removeu a tarefa",
}


def _shorten(content: str) -> str:
    text = " ".join(content.split())
    if len(text) <= DESCRIPTION_LIMIT:
        return text
    return f"{text[: DESCRIPTION_LIMIT - 1].rstrip()}…"


def _task_description(audit: TaskAuditLog) -> str:
    label = TASK_ACTION_LABELS.get(audit.action, "Alterou a tarefa")
    return f"{label} “{audit.task_title or 'sem título'}”."


def _week_bounds(now: datetime) -> tuple[datetime, datetime]:
    local = as_utc(now).astimezone(SAO_PAULO)
    start = (local - timedelta(days=local.weekday())).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return start.astimezone(UTC), (start + timedelta(days=7)).astimezone(UTC)


def _month_bounds(now: datetime) -> tuple[datetime, datetime]:
    local = as_utc(now).astimezone(SAO_PAULO)
    start = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1)
    else:
        end = start.replace(month=start.month + 1)
    return start.astimezone(UTC), end.astimezone(UTC)


class DashboardManager:
    """Consulta os indicadores do Dashboard a partir dos dados existentes."""

    def _accessible_board_ids(self, user: User):
        if user.is_superuser:
            return select(Board.id)
        return accessible_board_ids(user)

    async def summary(
        self, session: AsyncSession, user: User, now: datetime | None = None
    ) -> DashboardSummary:
        current = as_utc(now or datetime.now(UTC))
        week_start, week_end = _week_bounds(current)
        month_start, month_end = _month_bounds(current)

        progress_rows = (
            await session.execute(
                select(
                    Board.id,
                    func.count(Task.id),
                    func.sum(
                        case(
                            (
                                and_(
                                    BoardColumn.status == BoardColumnStatus.DONE,
                                    Task.id.is_not(None),
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                )
                .select_from(Board)
                .outerjoin(BoardColumn, BoardColumn.board_id == Board.id)
                .outerjoin(Task, Task.column_id == BoardColumn.id)
                .where(Board.id.in_(self._accessible_board_ids(user)))
                .group_by(Board.id)
            )
        ).all()

        completed_projects = 0
        progress_values: list[float] = []
        for _, total, done in progress_rows:
            done = done or 0
            if total and done == total:
                completed_projects += 1
            elif total:
                progress_values.append(done / total * 100)

        average_progress = (
            round(sum(progress_values) / len(progress_values)) if progress_values else 0
        )

        hours_total = await session.scalar(
            select(func.coalesce(func.sum(WorkSession.duration_seconds), 0)).where(
                WorkSession.user_id == user.id,
                WorkSession.ended_at.is_not(None),
            )
        )
        hours_week = await session.scalar(
            select(func.coalesce(func.sum(WorkSession.duration_seconds), 0)).where(
                WorkSession.user_id == user.id,
                WorkSession.ended_at.is_not(None),
                WorkSession.ended_at >= week_start,
                WorkSession.ended_at < week_end,
            )
        )

        accessible_boards = self._accessible_board_ids(user)
        completed_tasks = await session.scalar(
            select(func.count(Task.id))
            .select_from(Task)
            .join(BoardColumn, Task.column_id == BoardColumn.id)
            .where(
                Task.assignee_id == user.id,
                BoardColumn.status == BoardColumnStatus.DONE,
                BoardColumn.board_id.in_(accessible_boards),
            )
        )
        completed_tasks_week = await session.scalar(
            select(func.count(Task.id))
            .select_from(Task)
            .join(BoardColumn, Task.column_id == BoardColumn.id)
            .where(
                Task.assignee_id == user.id,
                BoardColumn.status == BoardColumnStatus.DONE,
                BoardColumn.board_id.in_(accessible_boards),
                Task.completed_at >= week_start,
                Task.completed_at < week_end,
            )
        )

        badges_earned = await session.scalar(
            select(func.count(UserBadge.id)).where(UserBadge.user_id == user.id)
        )
        badges_month = await session.scalar(
            select(func.count(UserBadge.id)).where(
                UserBadge.user_id == user.id,
                UserBadge.awarded_at >= month_start,
                UserBadge.awarded_at < month_end,
            )
        )

        return DashboardSummary(
            hours_total_seconds=int(hours_total or 0),
            hours_week_seconds=int(hours_week or 0),
            active_projects=len(progress_rows) - completed_projects,
            completed_projects=completed_projects,
            completed_tasks=int(completed_tasks or 0),
            completed_tasks_week=int(completed_tasks_week or 0),
            badges_earned=int(badges_earned or 0),
            badges_month=int(badges_month or 0),
            average_progress_percent=average_progress,
        )

    async def weekly_activity(
        self,
        session: AsyncSession,
        user: User,
        now: datetime | None = None,
    ) -> list[WeeklyActivityPoint]:
        current = as_utc(now or datetime.now(UTC))
        week_start, week_end = _week_bounds(current)
        local_start = week_start.astimezone(SAO_PAULO).date()
        buckets = {local_start + timedelta(days=offset): 0 for offset in range(7)}

        rows = await session.execute(
            select(WorkSession.ended_at, WorkSession.duration_seconds).where(
                WorkSession.user_id == user.id,
                WorkSession.ended_at.is_not(None),
                WorkSession.ended_at >= week_start,
                WorkSession.ended_at < week_end,
            )
        )
        for ended_at, duration_seconds in rows:
            local_date = as_utc(ended_at).astimezone(SAO_PAULO).date()
            buckets[local_date] += duration_seconds

        return [
            WeeklyActivityPoint(date=day, duration_seconds=seconds)
            for day, seconds in buckets.items()
        ]

    async def recent_activity(
        self,
        session: AsyncSession,
        user: User,
        limit: int = 10,
    ) -> list[RecentActivityItem]:
        limit = max(1, min(limit, 50))
        items: list[RecentActivityItem] = []
        accessible_boards = self._accessible_board_ids(user)

        audits = await session.execute(
            select(TaskAuditLog, Board.id, Board.title)
            .outerjoin(Task, Task.id == TaskAuditLog.task_id)
            .outerjoin(BoardColumn, BoardColumn.id == Task.column_id)
            .outerjoin(Board, Board.id == BoardColumn.board_id)
            .where(
                TaskAuditLog.user_id == user.id,
                or_(
                    TaskAuditLog.task_id.is_(None),
                    BoardColumn.board_id.in_(accessible_boards),
                ),
            )
            .order_by(TaskAuditLog.created_at.desc())
            .limit(limit)
        )
        for audit, board_id, board_title in audits:
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.TASK,
                    description=_task_description(audit),
                    occurred_at=audit.created_at,
                    board_id=board_id,
                    board_title=board_title,
                )
            )

        accessible_ids = set((await session.scalars(accessible_boards)).all())
        awards = await session.execute(
            select(UserBadge, Badge, Board.title)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .outerjoin(Board, Board.id == Badge.board_id)
            .where(UserBadge.user_id == user.id)
            .order_by(UserBadge.awarded_at.desc())
            .limit(limit)
        )
        for award, badge, board_title in awards:
            board_id = badge.board_id if badge.board_id in accessible_ids else None
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.BADGE,
                    description=f"Conquistou a badge “{badge.name}”.",
                    occurred_at=award.awarded_at,
                    board_id=board_id,
                    board_title=board_title if board_id else None,
                )
            )

        publications = await session.execute(
            select(Post, Board.title)
            .outerjoin(Board, Board.id == Post.project_id)
            .where(
                Post.user_id == user.id,
                Post.author_type == PostAuthorType.USER,
                or_(
                    Post.visibility == PostVisibility.PUBLIC,
                    Post.project_id.in_(accessible_boards),
                ),
            )
            .order_by(Post.created_at.desc())
            .limit(limit)
        )
        for publication, board_title in publications:
            board_id = publication.project_id if publication.project_id in accessible_ids else None
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.PUBLICATION,
                    description=_shorten(publication.content),
                    occurred_at=publication.created_at,
                    board_id=board_id,
                    board_title=board_title if board_id else None,
                )
            )

        items.sort(key=lambda item: as_utc(item.occurred_at), reverse=True)
        return items[:limit]

    async def recent_badges(
        self,
        session: AsyncSession,
        user: User,
        limit: int = 4,
    ) -> list[RecentBadge]:
        rows = await session.execute(
            select(UserBadge, Badge)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .where(UserBadge.user_id == user.id)
            .order_by(UserBadge.awarded_at.desc())
            .limit(max(1, min(limit, 20)))
        )
        return [
            RecentBadge(
                badge_id=badge.id,
                name=badge.name,
                icon=badge.icon,
                image_url=badge.image_url,
                tier=badge.tier,
                board_id=badge.board_id,
                awarded_at=award.awarded_at,
            )
            for award, badge in rows
        ]


dashboard_manager = DashboardManager()
