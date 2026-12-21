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
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.domains.usuarios.models import User


def utcnow() -> datetime:
    return datetime.now(UTC)


class BadgeGrantType(StrEnum):
    """Como a conquista chega ao usuário."""

    AUTOMATIC = "automatic"
    MERIT = "merit"


class BadgeCriteriaType(StrEnum):
    """Requisito avaliado para a concessão automática."""

    HOURS_WORKED = "hours_worked"


class BadgeRaridade(StrEnum):
    """Raridade visual e faixa padrão de Créditos da Badge."""

    COMUM = "comum"
    RARA = "rara"
    EPICA = "epica"
    LENDARIA = "lendaria"


class Badge(Base):
    """Catálogo de conquistas disponíveis na plataforma."""

    __tablename__ = "badges"
    __table_args__ = (
        UniqueConstraint("name", name="uq_badges_name"),
        CheckConstraint(
            "grant_type IN ('automatic', 'merit')",
            name="ck_badges_grant_type",
        ),
        CheckConstraint(
            "criteria_type IS NULL OR criteria_type IN ('hours_worked')",
            name="ck_badges_criteria_type",
        ),
        CheckConstraint(
            "(grant_type = 'automatic' AND criteria_type IS NOT NULL "
            "AND criteria_value IS NOT NULL AND criteria_value > 0) "
            "OR (grant_type = 'merit' AND criteria_type IS NULL "
            "AND criteria_value IS NULL)",
            name="ck_badges_criteria_consistency",
        ),
        CheckConstraint(
            "raridade IN ('comum', 'rara', 'epica', 'lendaria')",
            name="ck_badges_raridade",
        ),
        CheckConstraint(
            "credit_reward >= 0",
            name="ck_badges_credit_reward_non_negative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(64), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    grant_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=BadgeGrantType.AUTOMATIC,
        server_default=BadgeGrantType.AUTOMATIC,
    )
    criteria_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    criteria_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raridade: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=BadgeRaridade.COMUM,
        server_default=BadgeRaridade.COMUM,
    )
    credit_reward: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=50,
        server_default="50",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=func.now(),
        onupdate=utcnow,
        nullable=False,
    )


class UserBadge(Base):
    """Conquista obtida por um usuário.

    ``awarded_by_id`` e ``justification`` só existem para concessões por
    mérito: guardam o moderador responsável e o motivo da concessão.
    """

    __tablename__ = "user_badges"
    __table_args__ = (UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    badge_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("badges.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    awarded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True
    )
    awarded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=false(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(foreign_keys=[user_id], lazy="raise")
    awarded_by: Mapped["User | None"] = relationship(foreign_keys=[awarded_by_id], lazy="raise")
    badge: Mapped[Badge] = relationship(lazy="raise")
