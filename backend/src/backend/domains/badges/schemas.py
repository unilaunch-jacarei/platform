import uuid
from datetime import UTC, datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.domains.badges.models import BadgeCriteriaType, BadgeGrantType, BadgeRaridade
from backend.domains.creditos.models import DEFAULT_CREDIT_REWARD_BY_RARIDADE

MAX_PINNED_BADGES = 3


def _normalize_text(value: str | None) -> str | None:
    if value is None or not isinstance(value, str):
        return value
    return " ".join(value.split())


def validate_grant_criteria(
    grant_type: BadgeGrantType,
    criteria_type: BadgeCriteriaType | None,
    criteria_value: int | None,
) -> None:
    """Garante a coerência entre o tipo de concessão e o critério.

    Conquistas automáticas exigem um critério mensurável; conquistas por
    mérito não podem declarar critério algum.
    """
    if grant_type == BadgeGrantType.AUTOMATIC:
        if criteria_type is None or criteria_value is None:
            msg = "Conquistas automáticas exigem tipo e valor de critério"
            raise ValueError(msg)
        if criteria_value < 1:
            msg = "O valor do critério deve ser maior que zero"
            raise ValueError(msg)
        return

    if criteria_type is not None or criteria_value is not None:
        msg = "Conquistas por mérito não possuem critério automático"
        raise ValueError(msg)


class BadgeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    description: str | None = None
    icon: str | None = Field(default=None, max_length=64)
    image_url: str | None = Field(default=None, max_length=500)
    grant_type: BadgeGrantType = Field(default=BadgeGrantType.AUTOMATIC)
    criteria_type: BadgeCriteriaType | None = None
    criteria_value: int | None = Field(default=None, ge=1)
    raridade: BadgeRaridade = Field(default=BadgeRaridade.COMUM)
    credit_reward: int | None = Field(default=None, ge=0)

    @field_validator("name", "description", "icon", "image_url", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return _normalize_text(value)

    @model_validator(mode="after")
    def check_criteria(self) -> Self:
        validate_grant_criteria(self.grant_type, self.criteria_type, self.criteria_value)
        if self.credit_reward is None:
            self.credit_reward = DEFAULT_CREDIT_REWARD_BY_RARIDADE[self.raridade.value]
        return self


class BadgeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    icon: str | None = Field(default=None, max_length=64)
    image_url: str | None = Field(default=None, max_length=500)
    grant_type: BadgeGrantType | None = None
    criteria_type: BadgeCriteriaType | None = None
    criteria_value: int | None = Field(default=None, ge=1)
    raridade: BadgeRaridade | None = None
    credit_reward: int | None = Field(default=None, ge=0)

    @field_validator("name", "description", "icon", "image_url", mode="before")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        return _normalize_text(value)


class BadgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    icon: str | None
    image_url: str | None
    grant_type: BadgeGrantType
    criteria_type: BadgeCriteriaType | None
    criteria_value: int | None
    raridade: BadgeRaridade
    credit_reward: int
    created_at: datetime
    updated_at: datetime


class BadgeAwardUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str | None = None


class AwardBadgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: uuid.UUID
    justification: str | None = Field(default=None, max_length=1000)

    @field_validator("justification", mode="before")
    @classmethod
    def normalize_justification(cls, value: str | None) -> str | None:
        return _normalize_text(value)


class UserBadgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    badge_id: uuid.UUID
    user_id: uuid.UUID
    awarded_at: datetime
    awarded_by_id: uuid.UUID | None
    justification: str | None
    is_pinned: bool = False
    badge: BadgeRead | None = None
    user: BadgeAwardUserRead | None = None

    @field_validator("awarded_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class PinBadgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_pinned: bool


class ComunidadeUserRead(BaseModel):
    """Representação pública de participante para o feed de conquistas (sem e-mail)."""

    id: uuid.UUID
    nome: str
    papel_conta: str


class ComunidadeBadgeAwardRead(BaseModel):
    id: uuid.UUID
    badge: BadgeRead
    user: ComunidadeUserRead
    awarded_at: datetime
    is_pinned: bool

    @field_validator("awarded_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
