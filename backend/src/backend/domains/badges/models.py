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
    Text,
    UniqueConstraint,
    func,
    text,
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


class BadgeTier(StrEnum):
    COMMON = "common"
    RARE = "rare"
    LEGENDARY = "legendary"


class Badge(Base):
    """Catálogo de conquistas disponíveis na plataforma."""

    __tablename__ = "badges"
    __table_args__ = (
        Index("uq_badges_board_name", "board_id", "name", unique=True),
        Index(
            "uq_badges_global_name",
            "name",
            unique=True,
            postgresql_where=text("board_id IS NULL"),
            sqlite_where=text("board_id IS NULL"),
        ),
        CheckConstraint(
            "grant_type IN ('automatic', 'merit')",
            name="ck_badges_grant_type",
        ),
        CheckConstraint(
            "tier IN ('common', 'rare', 'legendary')",
            name="ck_badges_tier",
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
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    board_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    icon: Mapped[str | None] = mapped_column(String(64), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tier: Mapped[str] = mapped_column(
        String(12), default=BadgeTier.COMMON, server_default=BadgeTier.COMMON, nullable=False
    )
    relief_svg: Mapped[str | None] = mapped_column(Text, nullable=True)
    grant_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=BadgeGrantType.AUTOMATIC,
        server_default=BadgeGrantType.AUTOMATIC,
    )
    criteria_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    criteria_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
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
    __table_args__ = (
        UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),
        Index("ix_user_badges_user_awarded", "user_id", "awarded_at"),
    )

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
    signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    signature_algorithm: Mapped[str | None] = mapped_column(String(20), nullable=True)
    signature_key_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship(foreign_keys=[user_id], lazy="raise")
    awarded_by: Mapped["User | None"] = relationship(foreign_keys=[awarded_by_id], lazy="raise")
    badge: Mapped[Badge] = relationship(lazy="raise")
