from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, field_validator

from backend.durations import as_utc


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
    PUBLICATION = "publication"


class RecentActivityItem(BaseModel):
    kind: RecentActivityKind
    description: str
    occurred_at: datetime
    board_id: uuid.UUID | None = None
    board_title: str | None = None

    _normalize_occurred_at = field_validator("occurred_at")(as_utc)


class RecentBadge(BaseModel):
    badge_id: uuid.UUID
    name: str
    icon: str | None
    image_url: str | None
    tier: str
    board_id: uuid.UUID | None
    awarded_at: datetime

    _normalize_awarded_at = field_validator("awarded_at")(as_utc)


class DashboardRead(BaseModel):
    """Envelope com os indicadores, o gráfico e as listas recentes do Dashboard."""

    summary: DashboardSummary
    weekly_activity: list[WeeklyActivityPoint]
    recent_activity: list[RecentActivityItem]
    recent_badges: list[RecentBadge]
