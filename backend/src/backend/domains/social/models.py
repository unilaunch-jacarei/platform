import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.domains.boards.models import Board
    from backend.domains.usuarios.models import User


def utcnow() -> datetime:
    return datetime.now(UTC)


class PostAuthorType(StrEnum):
    """Quem produziu a publicação."""

    USER = "user"  # escrita por um usuário
    SYSTEM = "system"  # atividade registrada pela plataforma


class PostType(StrEnum):
    """Categoria de conteúdo da publicação."""

    STATUS = "status"  # texto livre escrito pelo usuário
    TASK = "task"  # task concluída
    BADGE = "badge"  # badge conquistada
    PROJECT = "project"  # entrada ou atualização em projeto
    VALIDATION = "validation"  # validação de horas


class PostEventType(StrEnum):
    """Evento de origem de uma atividade registrada pela plataforma."""

    TASK = "task"
    BADGE = "badge"
    PROJECT = "project"
    VALIDATION = "validation"


class PostVisibility(StrEnum):
    """Público da publicação: global ou restrito ao projeto de origem."""

    PUBLIC = "public"
    PROJECT = "project"


class Post(Base):
    """Publicação do feed social.

    ``author_type`` distingue o que foi escrito por um usuário do que foi
    registrado pela plataforma. Em ambos os casos ``user_id`` aponta para o
    usuário exibido: o autor quando a publicação é escrita e o sujeito da
    atividade quando ela é gerada pela plataforma. O vínculo com projeto é
    opcional e ``event_type``/``event_id`` referenciam o evento de origem
    apenas quando a publicação é automática.
    """

    __tablename__ = "posts"
    __table_args__ = (
        CheckConstraint(
            "author_type IN ('user', 'system')",
            name="ck_posts_author_type",
        ),
        CheckConstraint(
            "post_type IN ('status', 'task', 'badge', 'project', 'validation')",
            name="ck_posts_post_type",
        ),
        CheckConstraint(
            "event_type IS NULL OR event_type IN ('task', 'badge', 'project', 'validation')",
            name="ck_posts_event_type",
        ),
        CheckConstraint(
            "(event_type IS NULL AND event_id IS NULL) "
            "OR (event_type IS NOT NULL AND event_id IS NOT NULL)",
            name="ck_posts_event_consistency",
        ),
        Index("ix_posts_post_type_created_at", "post_type", "created_at"),
        Index("ix_posts_project_id_created_at", "project_id", "created_at"),
        Index("ix_posts_user_created", "user_id", "created_at"),
        Index(
            "uq_posts_event_type_event_id",
            "event_type",
            "event_id",
            unique=True,
            postgresql_where=text("event_id IS NOT NULL"),
            sqlite_where=text("event_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_type: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=PostAuthorType.USER,
        server_default=PostAuthorType.USER,
    )
    post_type: Mapped[str] = mapped_column(
        String(12),
        nullable=False,
        default=PostType.STATUS,
        server_default=PostType.STATUS,
    )
    visibility: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=PostVisibility.PUBLIC,
        server_default=PostVisibility.PUBLIC,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("boards.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    event_type: Mapped[str | None] = mapped_column(String(12), nullable=True)
    event_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        onupdate=utcnow,
        nullable=False,
    )

    user: Mapped["User"] = relationship(lazy="raise")
    project: Mapped["Board | None"] = relationship(lazy="raise")
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="post", cascade="all, delete-orphan", lazy="raise"
    )
    likes: Mapped[list["PostLike"]] = relationship(
        back_populates="post", cascade="all, delete-orphan", lazy="raise"
    )
    bookmarks: Mapped[list["PostBookmark"]] = relationship(
        back_populates="post", cascade="all, delete-orphan", lazy="raise"
    )


class Comment(Base):
    """Comentário de uma publicação, com um nível de resposta no MVP.

    ``parent_id`` referencia outro comentário. No MVP apenas comentários de
    topo (``parent_id IS NULL``) podem receber respostas; a regra é validada
    no manager.
    """

    __tablename__ = "comments"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("comments.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        onupdate=utcnow,
        nullable=False,
    )

    post: Mapped["Post"] = relationship(back_populates="comments", lazy="raise")
    author: Mapped["User"] = relationship(lazy="raise")
    parent: Mapped["Comment | None"] = relationship(
        "Comment", remote_side="Comment.id", lazy="raise"
    )
    replies: Mapped[list["Comment"]] = relationship(
        back_populates="parent", cascade="all, delete-orphan", lazy="raise"
    )
    likes: Mapped[list["CommentLike"]] = relationship(
        back_populates="comment", cascade="all, delete-orphan", lazy="raise"
    )


class PostLike(Base):
    """Curtida de um usuário em uma publicação (uma por usuário e publicação)."""

    __tablename__ = "post_likes"
    __table_args__ = (UniqueConstraint("post_id", "user_id", name="uq_post_likes_post_user"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    post: Mapped["Post"] = relationship(back_populates="likes", lazy="raise")
    user: Mapped["User"] = relationship(lazy="raise")


class PostBookmark(Base):
    """Salvamento de uma publicação por um usuário (um por usuário e publicação)."""

    __tablename__ = "post_bookmarks"
    __table_args__ = (UniqueConstraint("post_id", "user_id", name="uq_post_bookmarks_post_user"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    post_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    post: Mapped["Post"] = relationship(back_populates="bookmarks", lazy="raise")
    user: Mapped["User"] = relationship(lazy="raise")


class CommentLike(Base):
    """Curtida de um usuário em um comentário (uma por usuário e comentário)."""

    __tablename__ = "comment_likes"
    __table_args__ = (
        UniqueConstraint("comment_id", "user_id", name="uq_comment_likes_comment_user"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    comment_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("comments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        nullable=False,
    )

    comment: Mapped["Comment"] = relationship(back_populates="likes", lazy="raise")
    user: Mapped["User"] = relationship(lazy="raise")
