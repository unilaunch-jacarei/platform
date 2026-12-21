import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class StartTimeEntryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    board_id: uuid.UUID


class TimeEntryRead(BaseModel):
    id: uuid.UUID
    board_id: uuid.UUID
    board_title: str | None = None
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: int
    status: Literal["open", "closed"]

    @field_validator("started_at", "ended_at")
    @classmethod
    def normalize_datetime(cls, value: datetime | None) -> datetime | None:
        return _ensure_utc(value)


class TimeEntryListRead(BaseModel):
    entries: list[TimeEntryRead] = Field(default_factory=list)
    total_duration_seconds: int = 0


class BoardPontoTimeRead(BaseModel):
    """Tempo do Ponto em um Projeto (fonte rotulada: Ponto, nunca somado ao Companion)."""

    board_id: uuid.UUID
    board_title: str
    source: Literal["ponto"] = "ponto"
    total_duration_seconds: int = 0
    entries_count: int = 0
