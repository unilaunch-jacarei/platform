"""Modelos da Contratação.

Uma **Vaga** é uma posição aberta em um Projeto em ``contratando``; cada Vaga
carrega sua própria **Constraint** (restrição de dedicação, como "dedicação
exclusiva de 4 h/dia" ou "horário fixo 14h às segundas a sextas") e recebe
**Candidaturas** de Desenvolvedores — no máximo uma por pessoa por Vaga.
"""

import uuid
from datetime import datetime
from enum import StrEnum

from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


class ConstraintTipo(StrEnum):
    """Tipos de Constraint que a UI exibe como chips."""

    DEDICACAO_EXCLUSIVA_HORAS_DIA = "dedicacao_exclusiva_horas_dia"
    HORARIO_FIXO = "horario_fixo"
    OUTRA = "outra"


class CandidaturaStatus(StrEnum):
    """Ciclo de vida de uma Candidatura."""

    PENDENTE = "pendente"
    SELECIONADA = "selecionada"
    REJEITADA = "rejeitada"


class Vaga(Base):
    __tablename__ = "vagas"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    board_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("boards.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    quantidade_pessoas: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    pagamento_por_hora: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    desafio: Mapped[str | None] = mapped_column(Text, nullable=True)
    prazo_dias: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.now, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.now,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    board: Mapped["Board"] = relationship(lazy="raise")
    constraint: Mapped["Constraint | None"] = relationship(
        back_populates="vaga",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="raise",
    )
    candidaturas: Mapped[list["Candidatura"]] = relationship(
        back_populates="vaga", cascade="all, delete-orphan", lazy="raise"
    )


class Constraint(Base):
    __tablename__ = "constraints"
    __table_args__ = (
        CheckConstraint(
            "tipo IN ('dedicacao_exclusiva_horas_dia', 'horario_fixo', 'outra')",
            name="ck_constraints_tipo",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    vaga_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("vagas.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    tipo: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=ConstraintTipo.OUTRA,
        server_default=ConstraintTipo.OUTRA,
    )
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)
    horas_por_dia: Mapped[int | None] = mapped_column(Integer, nullable=True)
    horario_inicio: Mapped[str | None] = mapped_column(String(5), nullable=True)
    horario_fim: Mapped[str | None] = mapped_column(String(5), nullable=True)
    dias_semana: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.now, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.now,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    vaga: Mapped["Vaga"] = relationship(back_populates="constraint", lazy="raise")


class Candidatura(Base):
    __tablename__ = "candidaturas"
    __table_args__ = (
        UniqueConstraint("vaga_id", "candidato_id", name="uq_candidaturas_vaga_candidato"),
        CheckConstraint(
            "status IN ('pendente', 'selecionada', 'rejeitada')",
            name="ck_candidaturas_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    vaga_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("vagas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidato_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    mensagem: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=CandidaturaStatus.PENDENTE,
        server_default=CandidaturaStatus.PENDENTE,
    )
    selecionada_por_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    selecionada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.now, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.now,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    vaga: Mapped["Vaga"] = relationship(back_populates="candidaturas", lazy="raise")
    candidato: Mapped["User"] = relationship(foreign_keys=[candidato_id], lazy="raise")
    selecionada_por: Mapped["User | None"] = relationship(
        foreign_keys=[selecionada_por_id], lazy="raise"
    )


from typing import TYPE_CHECKING  # noqa: E402

if TYPE_CHECKING:
    from backend.domains.boards.models import Board
    from backend.domains.usuarios.models import User
