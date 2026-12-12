import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domains.boards.models import TaskPriority


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class CompanionUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str | None = None


class CompanionProjectRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    role: str
    in_progress_task_count: int


class CompanionTaskRead(BaseModel):
    id: uuid.UUID
    board_id: uuid.UUID
    board_title: str
    column_id: uuid.UUID
    column_name: str
    title: str
    description: str | None
    priority: TaskPriority
    due_date: datetime | None
    updated_at: datetime

    @field_validator("due_date", "updated_at")
    @classmethod
    def normalize_datetime(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value)


class WorkSessionRead(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID | None
    board_id: uuid.UUID
    board_title: str | None = None
    task_title: str | None
    started_at: datetime
    last_heartbeat_at: datetime
    ended_at: datetime | None
    duration_seconds: int
    status: Literal["active", "finished"]

    @field_validator("started_at", "last_heartbeat_at", "ended_at")
    @classmethod
    def normalize_datetime(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value)


class WorkSessionHistoryRead(BaseModel):
    """Sessão encerrada exibida no histórico de horas do usuário."""

    id: uuid.UUID
    task_id: uuid.UUID | None
    task_title: str | None
    board_id: uuid.UUID
    board_title: str
    started_at: datetime
    ended_at: datetime
    duration_seconds: int

    @field_validator("started_at", "ended_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        normalized = _ensure_utc(value)
        assert normalized is not None
        return normalized


class WorkSessionPage(BaseModel):
    """Página do histórico de horas com cursor para continuar a navegação."""

    items: list[WorkSessionHistoryRead] = Field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False


class WorkHourTotalRead(BaseModel):
    """Total de horas encerradas de um usuário em um projeto."""

    board_id: uuid.UUID
    board_title: str
    total_duration_seconds: int
    sessions_count: int
    last_session_at: datetime | None

    @field_validator("last_session_at")
    @classmethod
    def normalize_datetime(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value)


class WorkHoursSummaryRead(BaseModel):
    """Resumo das horas encerradas do usuário, por projeto."""

    total_duration_seconds: int
    sessions_count: int
    projects: list[WorkHourTotalRead] = Field(default_factory=list)


class BoardMemberHoursRead(BaseModel):
    user: CompanionUserRead
    total_duration_seconds: int
    sessions_count: int


class BoardWorkHoursRead(BaseModel):
    board_id: uuid.UUID
    board_title: str
    total_duration_seconds: int
    members: list[BoardMemberHoursRead] = Field(default_factory=list)


class StartWorkRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: uuid.UUID


class HeartbeatRead(BaseModel):
    session: WorkSessionRead
    elapsed_seconds: int


class ScreenshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    work_session_id: uuid.UUID
    task_id: uuid.UUID | None
    task_title: str | None
    captured_at: datetime
    content_type: str
    width: int
    height: int
    size_bytes: int
    monitor_label: str | None
    user: CompanionUserRead

    @field_validator("captured_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        normalized = _ensure_utc(value)
        assert normalized is not None
        return normalized


class ScreenshotTaskGroupRead(BaseModel):
    task_id: uuid.UUID | None
    task_title: str
    column_name: str | None = None
    assignee: CompanionUserRead | None = None
    total_duration_seconds: int
    screenshots: list[ScreenshotRead] = Field(default_factory=list)


class BoardScreenshotsRead(BaseModel):
    board_id: uuid.UUID
    board_title: str
    total_screenshots: int
    tasks: list[ScreenshotTaskGroupRead] = Field(default_factory=list)
