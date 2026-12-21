import uuid
from datetime import UTC, datetime

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base

DEFAULT_CREDIT_REWARD_BY_RARIDADE: dict[str, int] = {
    "comum": 50,
    "rara": 150,
    "epica": 350,
    "lendaria": 750,
}


def utcnow() -> datetime:
    return datetime.now(UTC)


class CreditLedgerEntry(Base):
    """Lançamento imutável e idempotente no livro-razão de Créditos."""

    __tablename__ = "credit_ledger"
    __table_args__ = (
        CheckConstraint("delta != 0", name="ck_credit_ledger_delta_nonzero"),
        UniqueConstraint("user_id", "source_type", "source_id", name="uq_credit_ledger_source"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    delta: Mapped[int] = mapped_column(Integer, nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    source_id: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
