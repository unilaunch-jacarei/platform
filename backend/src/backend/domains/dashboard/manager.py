from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.badges.models import Badge, UserBadge
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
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
from backend.domains.social.models import Post, PostAuthorType
from backend.durations import as_utc

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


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

    def _member_board_ids(self, user_id: uuid.UUID):
        return (
            select(Board.id)
            .outerjoin(BoardMember, BoardMember.board_id == Board.id)
            .where(or_(Board.owner_id == user_id, BoardMember.user_id == user_id))
            .distinct()
        )

    async def summary(
        self, session: AsyncSession, user_id: uuid.UUID, now: datetime | None = None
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
                            (BoardColumn.status == BoardColumnStatus.DONE, 1),
                            else_=0,
                        )
                    ),
                )
                .select_from(Board)
                .outerjoin(BoardColumn, BoardColumn.board_id == Board.id)
                .outerjoin(Task, Task.column_id == BoardColumn.id)
                .where(Board.id.in_(self._member_board_ids(user_id)))
                .group_by(Board.id)
            )
        ).all()

        completed_projects = 0
        progress_values: list[float] = []
        for _, total, done in progress_rows:
            done = done or 0
            if total:
                progress_values.append(done / total * 100)
            if total and done == total:
                completed_projects += 1

        average_progress = (
            round(sum(progress_values) / len(progress_values)) if progress_values else 0
        )

        hours_total = await session.scalar(
            select(func.coalesce(func.sum(WorkSession.duration_seconds), 0)).where(
                WorkSession.user_id == user_id,
                WorkSession.ended_at.is_not(None),
            )
        )
        hours_week = await session.scalar(
            select(func.coalesce(func.sum(WorkSession.duration_seconds), 0)).where(
                WorkSession.user_id == user_id,
                WorkSession.ended_at.is_not(None),
                WorkSession.ended_at >= week_start,
                WorkSession.ended_at < week_end,
            )
        )

        completed_tasks = await session.scalar(
            select(func.count(Task.id))
            .select_from(Task)
            .join(BoardColumn, Task.column_id == BoardColumn.id)
            .where(
                Task.assignee_id == user_id,
                BoardColumn.status == BoardColumnStatus.DONE,
            )
        )
        completed_tasks_week = await session.scalar(
            select(func.count(Task.id))
            .select_from(Task)
            .join(BoardColumn, Task.column_id == BoardColumn.id)
            .where(
                Task.assignee_id == user_id,
                BoardColumn.status == BoardColumnStatus.DONE,
                Task.completed_at >= week_start,
                Task.completed_at < week_end,
            )
        )

        badges_earned = await session.scalar(
            select(func.count(UserBadge.id)).where(UserBadge.user_id == user_id)
        )
        badges_month = await session.scalar(
            select(func.count(UserBadge.id)).where(
                UserBadge.user_id == user_id,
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
        user_id: uuid.UUID,
        now: datetime | None = None,
    ) -> list[WeeklyActivityPoint]:
        current = as_utc(now or datetime.now(UTC))
        week_start, week_end = _week_bounds(current)
        local_start = week_start.astimezone(SAO_PAULO).date()
        buckets = {local_start + timedelta(days=offset): 0 for offset in range(7)}

        rows = await session.execute(
            select(WorkSession.ended_at, WorkSession.duration_seconds).where(
                WorkSession.user_id == user_id,
                WorkSession.ended_at.is_not(None),
                WorkSession.ended_at >= week_start,
                WorkSession.ended_at < week_end,
            )
        )
        for ended_at, duration_seconds in rows:
            local_date = as_utc(ended_at).astimezone(SAO_PAULO).date()
            if local_date in buckets:
                buckets[local_date] += duration_seconds

        return [
            WeeklyActivityPoint(date=day, duration_seconds=seconds)
            for day, seconds in buckets.items()
        ]

    async def recent_activity(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 10,
    ) -> list[RecentActivityItem]:
        limit = max(1, min(limit, 50))
        items: list[RecentActivityItem] = []

        audits = await session.scalars(
            select(TaskAuditLog)
            .where(TaskAuditLog.user_id == user_id)
            .order_by(TaskAuditLog.created_at.desc())
            .limit(limit)
        )
        for audit in audits:
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.TASK,
                    description=audit.changes or f"{audit.task_title or 'Tarefa'}: {audit.action}",
                    occurred_at=audit.created_at,
                )
            )

        awards = await session.execute(
            select(UserBadge, Badge)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .where(UserBadge.user_id == user_id)
            .order_by(UserBadge.awarded_at.desc())
            .limit(limit)
        )
        for award, badge in awards:
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.BADGE,
                    description=f"Conquistou a badge “{badge.name}”.",
                    occurred_at=award.awarded_at,
                    board_id=badge.board_id,
                )
            )

        posts = await session.execute(
            select(Post, Board.title)
            .outerjoin(Board, Board.id == Post.project_id)
            .where(
                Post.user_id == user_id,
                Post.author_type == PostAuthorType.USER,
            )
            .order_by(Post.created_at.desc())
            .limit(limit)
        )
        for post, board_title in posts:
            items.append(
                RecentActivityItem(
                    kind=RecentActivityKind.POST,
                    description=post.content,
                    occurred_at=post.created_at,
                    board_id=post.project_id,
                    board_title=board_title,
                )
            )

        items.sort(key=lambda item: as_utc(item.occurred_at), reverse=True)
        return items[:limit]

    async def recent_badges(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        limit: int = 4,
    ) -> list[RecentBadge]:
        rows = await session.execute(
            select(UserBadge, Badge)
            .join(Badge, Badge.id == UserBadge.badge_id)
            .where(UserBadge.user_id == user_id)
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
