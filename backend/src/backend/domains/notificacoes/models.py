import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.domains.boards.models import Board, Task
    from backend.domains.social.models import Post
    from backend.domains.usuarios.models import User


def utcnow() -> datetime:
    return datetime.now(UTC)


class NotificacaoTipo(StrEnum):
    """Motivo pelo qual o destinatário recebe a notificação."""

    BADGE = "badge"
    COMMENT = "comment"
    REPLY = "reply"
    LIKE = "like"
    TASK_ASSIGNED = "task_assigned"
    TASK_COMPLETED = "task_completed"
    TASK_COMMENT = "task_comment"
    TASK_REPLY = "task_reply"
    TASK_MENTION = "task_mention"


class NotificacaoEvento(StrEnum):
    """Registro de origem referenciado por ``event_type``/``event_id``."""

    POST = "post"
    COMMENT = "comment"
    TASK = "task"
    BADGE_AWARD = "badge_award"


class Notificacao(Base):
    """Item da lista de notificações de um destinatário.

    ``recipient_id`` é o destinatário, dono da lista. ``actor_id`` é o autor da
    ação que gerou o evento e pode ser nulo quando a conta dele for apagada.
    ``event_type``/``event_id`` identificam o evento de origem e formam, com
    destinatário e tipo, a chave que impede notificação duplicada; a curtida
    agregada usa a publicação como evento e incrementa ``count``.
    ``board_id``, ``task_id`` e ``post_id`` permitem recalcular a visibilidade
    na leitura e sobrevivem ao alvo apagado, para esconder o item sem perder o
    histórico.
    """

    __tablename__ = "notificacoes"
    __table_args__ = (
        CheckConstraint(
            "type IN ('badge', 'comment', 'reply', 'like', 'task_assigned', "
            "'task_completed', 'task_comment', 'task_reply', 'task_mention')",
            name="ck_notificacoes_type",
        ),
        CheckConstraint("count >= 1", name="ck_notificacoes_count"),
        CheckConstraint(
            "(event_type IS NULL AND event_id IS NULL) "
            "OR (event_type IS NOT NULL AND event_id IS NOT NULL)",
            name="ck_notificacoes_event_consistency",
        ),
        Index("ix_notificacoes_recipient_created_at", "recipient_id", "created_at"),
        Index(
            "ix_notificacoes_recipient_unread",
            "recipient_id",
            postgresql_where=text("read_at IS NULL"),
            sqlite_where=text("read_at IS NULL"),
        ),
        Index(
            "uq_notificacoes_recipient_type_event",
            "recipient_id",
            "type",
            "event_type",
            "event_id",
            unique=True,
            postgresql_where=text("event_id IS NOT NULL"),
            sqlite_where=text("event_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    recipient_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    event_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    event_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    board_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("boards.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("tasks.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    post_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("posts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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

    recipient: Mapped["User"] = relationship(foreign_keys=[recipient_id], lazy="raise")
    actor: Mapped["User | None"] = relationship(foreign_keys=[actor_id], lazy="raise")
    board: Mapped["Board | None"] = relationship(lazy="raise")
    task: Mapped["Task | None"] = relationship(lazy="raise")
    post: Mapped["Post | None"] = relationship(lazy="raise")
