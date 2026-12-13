from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.domains.social.models import PostAuthorType, PostEventType, PostType
from backend.domains.usuarios.schemas import ImagemDePerfilRead, imagem_de_perfil_do_usuario

if TYPE_CHECKING:
    from backend.domains.usuarios.models import User


class PostCreate(BaseModel):
    """Entrada para uma publicação manual de texto."""

    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=5000)
    project_id: uuid.UUID | None = None

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return " ".join(value.split())


class PostAuthorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nome: str
    email: str
    imagem: ImagemDePerfilRead | None = None

    @classmethod
    def from_user(cls, user: User) -> PostAuthorRead:
        return cls(
            id=user.id,
            nome=user.nome,
            email=user.email,
            imagem=imagem_de_perfil_do_usuario(user),
        )


class PostProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str


class PostRead(BaseModel):
    """Dados necessários para renderizar o card de uma publicação no feed."""

    id: uuid.UUID
    author_type: PostAuthorType
    post_type: PostType
    content: str
    project_id: uuid.UUID | None
    project: PostProjectRead | None
    event_type: PostEventType | None
    event_id: uuid.UUID | None
    image_url: str | None
    is_edited: bool
    author: PostAuthorRead
    likes_count: int
    comments_count: int
    liked: bool
    saved: bool
    is_own: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class PostPage(BaseModel):
    """Página da timeline com cursor para continuar a navegação."""

    items: list[PostRead]
    next_cursor: str | None = None
    has_more: bool = False


class CommentCreate(BaseModel):
    """Entrada para um comentário de topo ou uma resposta."""

    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return " ".join(value.split())


class CommentRead(BaseModel):
    """Comentário com autor, engajamento e respostas de primeiro nível."""

    id: uuid.UUID
    post_id: uuid.UUID
    parent_id: uuid.UUID | None
    content: str
    author: PostAuthorRead
    likes_count: int
    liked: bool
    is_own: bool
    replies: list[CommentRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class CommentPage(BaseModel):
    """Página de comentários com cursor para continuar a navegação."""

    items: list[CommentRead]
    next_cursor: str | None = None
    has_more: bool = False
