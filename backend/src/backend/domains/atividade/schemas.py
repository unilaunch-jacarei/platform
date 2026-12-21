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


class ActivityActorRead(BaseModel):
    """Quem gerou o sinal de Atividade."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str | None = None
    email: str | None = None
    papel_conta: str | None = None


class ActivityItemRead(BaseModel):
    """Sinal real da Atividade de um participante.

    `source` rotula a origem sem sombrear Ponto e Companion (ADR 0001):
    - `projeto`: criação, movimentação ou entrega de Tarefa;
    - `ponto`: registro de Ponto no Projeto;
    - `companion`: tempo contabilizado pelo Companion em uma Tarefa.
    """

    id: str
    source: Literal["projeto", "ponto", "companion"]
    action: str
    board_id: uuid.UUID | None = None
    board_title: str | None = None
    task_id: uuid.UUID | None = None
    task_title: str | None = None
    actor: ActivityActorRead | None = None
    detail: str | None = None
    duration_seconds: int | None = None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        normalized = _ensure_utc(value)
        assert normalized is not None
        return normalized


class ActivityFeedRead(BaseModel):
    items: list[ActivityItemRead] = Field(default_factory=list)
