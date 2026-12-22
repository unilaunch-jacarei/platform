import uuid
from datetime import datetime
from enum import StrEnum

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import CheckConstraint, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class PapelConta(StrEnum):
    """Papel de conta do participante na plataforma.

    Governa o que a pessoa faz na plataforma como um todo e é independente do
    papel que ela exerce em cada Projeto (``owner``/``admin``/``member``/``viewer``).
    """

    DESENVOLVEDOR = "desenvolvedor"
    CLIENTE = "cliente"
    GERENTE = "gerente"


class User(SQLAlchemyBaseUserTableUUID, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(
            "papel_conta IN ('desenvolvedor', 'cliente', 'gerente')",
            name="ck_usuarios_papel_conta",
        ),
        CheckConstraint(
            "presenca IN ('online', 'focado', 'invisivel')",
            name="ck_usuarios_presenca",
        ),
    )

    nome: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    papel_conta: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=PapelConta.DESENVOLVEDOR,
        server_default=PapelConta.DESENVOLVEDOR,
    )
    presenca: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="online",
        server_default="online",
    )
    presenca_atividade: Mapped[str | None] = mapped_column(String(255), nullable=True)
    presenca_projeto_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    presenca_visto_em: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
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
