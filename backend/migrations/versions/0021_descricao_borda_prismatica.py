"""Atualiza a descrição do efeito Borda Prismática."""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_descricao_borda_prismatica"
down_revision: str | Sequence[str] | None = "0020_feed_social"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DESCRICAO_ANTERIOR = "Contorno multicolorido com shimmer contínuo."
DESCRICAO_ATUAL = "Contorno multicolorido com brilho animado."

cosmeticos = sa.table("cosmeticos", sa.column("slug", sa.String), sa.column("descricao", sa.String))


def atualizar_descricao(anterior: str, atual: str) -> None:
    op.execute(
        cosmeticos.update()
        .where(cosmeticos.c.slug == "borda-prismatica", cosmeticos.c.descricao == anterior)
        .values(descricao=atual)
    )


def upgrade() -> None:
    atualizar_descricao(DESCRICAO_ANTERIOR, DESCRICAO_ATUAL)


def downgrade() -> None:
    atualizar_descricao(DESCRICAO_ATUAL, DESCRICAO_ANTERIOR)
