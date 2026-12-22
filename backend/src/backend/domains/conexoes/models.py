import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base

if TYPE_CHECKING:
    from backend.domains.usuarios.models import User


class Conexao(Base):
    """Vínculo social assimétrico: ``seguidor`` segue ``seguido`` sem aprovação.

    Colegas de Projeto são conexões naturais derivadas da lista de membros dos
    Projetos que participo — não geram linha nesta tabela.
    """

    __tablename__ = "conexoes"
    __table_args__ = (
        UniqueConstraint("seguidor_id", "seguido_id", name="uq_conexoes_seguidor_seguido"),
        CheckConstraint("seguidor_id <> seguido_id", name="ck_conexoes_nao_auto_seguir"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    seguidor_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    seguido_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    seguidor: Mapped["User"] = relationship(foreign_keys=[seguidor_id], lazy="raise")
    seguido: Mapped["User"] = relationship(foreign_keys=[seguido_id], lazy="raise")
