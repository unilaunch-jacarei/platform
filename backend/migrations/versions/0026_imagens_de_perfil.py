"""imagens de perfil: versão e instante na conta

Revision ID: 0026_imagens_de_perfil
Revises: 0025_notificacoes
Create Date: 2026-12-13 00:00:00.000000

A conta ganha a referência à imagem de perfil enviada no Perfil e o instante em
que ela foi trocada. As variantes WebP ficam no armazenamento local, atrás da
rota autenticada; o banco guarda apenas a versão, usada como ETag e como
invalidação de cache. Sem foto, as colunas ficam nulas e a interface volta à
inicial do Nome.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

revision: str = "0026_imagens_de_perfil"
down_revision: str | Sequence[str] | None = "0025_notificacoes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("usuarios") as batch:
        batch.add_column(sa.Column("imagem_id", GUID(), nullable=True))
        batch.add_column(
            sa.Column("imagem_atualizada_em", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("usuarios") as batch:
        batch.drop_column("imagem_atualizada_em")
        batch.drop_column("imagem_id")
