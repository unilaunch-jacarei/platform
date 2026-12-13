import uuid
from datetime import datetime
from enum import StrEnum

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Tema(StrEnum):
    """Aparência escolhida pelo usuário nas Configurações."""

    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"


class PreferenciasUsuario(Base):
    """Preferências de Configurações de uma conta.

    A relação é um para um com o usuário. A ausência da linha significa
    preferências padrão, então a tabela só guarda quem já alterou algo.
    """

    __tablename__ = "usuario_preferencias"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_usuario_preferencias_user_id"),
        CheckConstraint(
            "tema IN ('light', 'dark', 'system')",
            name="ck_usuario_preferencias_tema",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
    )
    tema: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=Tema.DARK,
        server_default=Tema.DARK,
    )
    notificar_interacoes: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notificar_badges: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    notificar_tarefas: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
