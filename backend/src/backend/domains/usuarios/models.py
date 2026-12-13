import uuid
from datetime import datetime

from fastapi_users_db_sqlalchemy import SQLAlchemyBaseUserTableUUID
from fastapi_users_db_sqlalchemy.generics import GUID
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class User(SQLAlchemyBaseUserTableUUID, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint(
            "semestre IS NULL OR (semestre >= 1 AND semestre <= 12)",
            name="ck_usuarios_semestre_range",
        ),
        CheckConstraint(
            "bio IS NULL OR length(bio) <= 500",
            name="ck_usuarios_bio_max_500",
        ),
    )

    nome: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    curso_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(),
        ForeignKey("academic_courses.id", ondelete="RESTRICT"),
        nullable=True,
    )
    semestre: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bio: Mapped[str | None] = mapped_column(String(500), nullable=True)
    imagem_id: Mapped[uuid.UUID | None] = mapped_column(GUID(), nullable=True)
    imagem_atualizada_em: Mapped[datetime | None] = mapped_column(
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
