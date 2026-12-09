from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from enum import StrEnum

from pydantic import BaseModel, field_validator


class DashboardSummary(BaseModel):
    """Indicadores agregados do usuário para os cartões do Dashboard."""

    hours_total_seconds: int
    hours_week_seconds: int
    active_projects: int
    completed_projects: int
    completed_tasks: int
    completed_tasks_week: int
    badges_earned: int
    badges_month: int
    average_progress_percent: int


class WeeklyActivityPoint(BaseModel):
    """Horas trabalhadas em um dia da semana corrente."""

    date: date
    duration_seconds: int


class RecentActivityKind(StrEnum):
    TASK = "task"
    BADGE = "badge"
    POST = "post"


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class RecentActivityItem(BaseModel):
    kind: RecentActivityKind
    description: str
    occurred_at: datetime
    board_id: uuid.UUID | None = None
    board_title: str | None = None

    _normalize_occurred_at = field_validator("occurred_at")(_ensure_utc)


class RecentBadge(BaseModel):
    badge_id: uuid.UUID
    name: str
    icon: str | None
    image_url: str | None
    tier: str
    board_id: uuid.UUID | None
    awarded_at: datetime

    _normalize_awarded_at = field_validator("awarded_at")(_ensure_utc)
