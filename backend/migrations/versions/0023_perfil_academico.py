"""perfil: curso, semestre e bio da conta

Revision ID: 0023_perfil_academico
Revises: 0022_dashboard_indicators
Create Date: 2026-12-12 00:00:00.000000

A conta ganha os dados acadêmicos do Perfil, todos opcionais e sem backfill. O
curso referencia somente o catálogo ``academic_courses`` e não pode ser apagado
enquanto estiver em uso. Os limites de semestre e de bio também valem no banco
para proteger a integridade fora da API.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

revision: str = "0023_perfil_academico"
down_revision: str | Sequence[str] | None = "0022_dashboard_indicators"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as batch:
        batch.add_column(sa.Column("curso_id", GUID(), nullable=True))
        batch.add_column(sa.Column("semestre", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("bio", sa.String(length=500), nullable=True))
        batch.create_foreign_key(
            "fk_usuarios_curso_id_academic_courses",
            "academic_courses",
            ["curso_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_usuarios_semestre_range",
            "semestre IS NULL OR (semestre >= 1 AND semestre <= 12)",
        )
        batch.create_check_constraint(
            "ck_usuarios_bio_max_500",
            "bio IS NULL OR length(bio) <= 500",
        )


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as batch:
        batch.drop_constraint("ck_usuarios_bio_max_500", type_="check")
        batch.drop_constraint("ck_usuarios_semestre_range", type_="check")
        batch.drop_constraint("fk_usuarios_curso_id_academic_courses", type_="foreignkey")
        batch.drop_column("bio")
        batch.drop_column("semestre")
        batch.drop_column("curso_id")
