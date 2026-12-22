import uuid
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domains.loja.schemas import EquipamentosRead
from backend.domains.social.models import MAX_SOCIAL_CONTENT_LENGTH

SocialFeedFilter = Literal["tudo", "seguindo", "publicacoes", "salvos"]


def _normalize_content(value: object, *, empty_message: str) -> object:
    if not isinstance(value, str):
        return value
    normalized = value.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        raise ValueError(empty_message)
    if len(normalized) > MAX_SOCIAL_CONTENT_LENGTH:
        raise ValueError(
            f"O conteúdo deve ter no máximo {MAX_SOCIAL_CONTENT_LENGTH} caracteres"
        )
    return normalized


def _ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class SocialAuthorRead(BaseModel):
    """Resumo público do autor — nunca inclui e-mail."""

    id: uuid.UUID
    nome: str | None = None
    papel_conta: str | None = None
    cosmeticos_equipados: EquipamentosRead = Field(default_factory=EquipamentosRead)


class SocialBoardRead(BaseModel):
    """Resumo opcional do Projeto vinculado à publicação."""

    id: uuid.UUID
    title: str


class SocialPostRead(BaseModel):
    id: uuid.UUID
    author: SocialAuthorRead
    board: SocialBoardRead | None = None
    content: str
    created_at: datetime
    updated_at: datetime
    likes_count: int = 0
    saves_count: int = 0
    comments_count: int = 0
    liked: bool = False
    saved: bool = False
    can_delete: bool = False

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        normalized = _ensure_utc(value)
        assert normalized is not None
        return normalized


class SocialPostCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str
    board_id: uuid.UUID | None = None

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: object) -> object:
        return _normalize_content(value, empty_message="A publicação não pode estar vazia")


class SocialPostInteractionRead(BaseModel):
    post_id: uuid.UUID
    liked: bool
    saved: bool
    likes_count: int
    saves_count: int
    comments_count: int


class SocialFeedRead(BaseModel):
    items: list[SocialPostRead] = Field(default_factory=list)


class SocialHistoryRead(SocialFeedRead):
    total: int
    page: int


class SocialCommentRead(BaseModel):
    id: uuid.UUID
    post_id: uuid.UUID
    parent_id: uuid.UUID | None = None
    author: SocialAuthorRead
    content: str
    created_at: datetime
    updated_at: datetime
    can_delete: bool = False

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        normalized = _ensure_utc(value)
        assert normalized is not None
        return normalized


class SocialCommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str
    parent_id: uuid.UUID | None = None

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: object) -> object:
        return _normalize_content(value, empty_message="O comentário não pode estar vazio")
