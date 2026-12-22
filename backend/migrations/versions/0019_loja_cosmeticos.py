"""loja de cosmeticos

Revision ID: 0019_loja_cosmeticos
Revises: 0018_creditos_e_badges
Create Date: 2026-12-21 20:00:00.000000

Cria as tabelas ``cosmeticos``, ``usuario_cosmeticos`` e ``usuario_equipamentos``
e semeia os 16 Cosméticos iniciais (4 por categoria, preços entre 50 e 900 Créditos).
"""

import uuid
from datetime import UTC, datetime
from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0019_loja_cosmeticos"
down_revision: str | Sequence[str] | None = "0018_creditos_e_badges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SEED_NAMESPACE = uuid.UUID("a4b8d9c2-7f3e-4e12-9a6b-2c5d8e0f1a3b")

SEED_COSMETICOS: tuple[dict[str, str | int], ...] = (
    # Molduras
    {
        "slug": "neon-violeta",
        "nome": "Neon Violeta",
        "descricao": "Contorno violeta vibrante inspirado no shell Ardósia Viva.",
        "categoria": "moldura",
        "raridade": "comum",
        "preco_creditos": 50,
        "token_key": "neon-violeta",
    },
    {
        "slug": "cristal-ciano",
        "nome": "Cristal Ciano",
        "descricao": "Moldura luminosa em tons de ciano e céu.",
        "categoria": "moldura",
        "raridade": "rara",
        "preco_creditos": 150,
        "token_key": "cristal-ciano",
    },
    {
        "slug": "aurora-dupla",
        "nome": "Aurora Dupla",
        "descricao": "Anel animado em gradiente rotativo com brilho suave.",
        "categoria": "moldura",
        "raridade": "epica",
        "preco_creditos": 350,
        "token_key": "aurora-dupla",
    },
    {
        "slug": "dourado-lendario",
        "nome": "Dourado Lendário",
        "descricao": "Coroa dourada pulsante para grandes contribuidores.",
        "categoria": "moldura",
        "raridade": "lendaria",
        "preco_creditos": 750,
        "token_key": "dourado-lendario",
    },
    # Capas
    {
        "slug": "nebulosa-violeta",
        "nome": "Nebulosa Violeta",
        "descricao": "Fundo suave com névoa violeta e profundidade.",
        "categoria": "capa",
        "raridade": "comum",
        "preco_creditos": 80,
        "token_key": "nebulosa-violeta",
    },
    {
        "slug": "horizonte-azul",
        "nome": "Horizonte Azul",
        "descricao": "Gradiente limpo remetendo ao amanhecer no horizonte.",
        "categoria": "capa",
        "raridade": "rara",
        "preco_creditos": 180,
        "token_key": "horizonte-azul",
    },
    {
        "slug": "grade-cyber",
        "nome": "Grade Cyber",
        "descricao": "Malha geométrica estilizada sobre superfície escura.",
        "categoria": "capa",
        "raridade": "epica",
        "preco_creditos": 400,
        "token_key": "grade-cyber",
    },
    {
        "slug": "constelacao-dourada",
        "nome": "Constelação Dourada",
        "descricao": "Céu estelar com pontos dourados e brilho sutil.",
        "categoria": "capa",
        "raridade": "lendaria",
        "preco_creditos": 800,
        "token_key": "constelacao-dourada",
    },
    # Efeitos
    {
        "slug": "brilho-sutil",
        "nome": "Brilho Sutil",
        "descricao": "Realce delicado na borda e sombra do seu Card de Perfil.",
        "categoria": "efeito",
        "raridade": "comum",
        "preco_creditos": 100,
        "token_key": "brilho-sutil",
    },
    {
        "slug": "borda-prismatica",
        "nome": "Borda Prismática",
        "descricao": "Contorno multicolorido com shimmer contínuo.",
        "categoria": "efeito",
        "raridade": "rara",
        "preco_creditos": 250,
        "token_key": "borda-prismatica",
    },
    {
        "slug": "vidro-estelar",
        "nome": "Vidro Estelar",
        "descricao": "Acabamento translúcido com reflexo luminoso diagonal.",
        "categoria": "efeito",
        "raridade": "epica",
        "preco_creditos": 450,
        "token_key": "vidro-estelar",
    },
    {
        "slug": "halo-lendario",
        "nome": "Halo Lendário",
        "descricao": "Aura pulsante de prestígio ao redor do Card de Perfil.",
        "categoria": "efeito",
        "raridade": "lendaria",
        "preco_creditos": 900,
        "token_key": "halo-lendario",
    },
    # Títulos
    {
        "slug": "construtor",
        "nome": "Construtor",
        "descricao": "Para quem transforma ideias em código todos os dias.",
        "categoria": "titulo",
        "raridade": "comum",
        "preco_creditos": 50,
        "token_key": "construtor",
    },
    {
        "slug": "noturno",
        "nome": "Noturno",
        "descricao": "Destaque especial para as sessões da madrugada.",
        "categoria": "titulo",
        "raridade": "rara",
        "preco_creditos": 150,
        "token_key": "noturno",
    },
    {
        "slug": "pioneiro",
        "nome": "Pioneiro",
        "descricao": "Reconhecimento de quem ajuda a desbravar novos projetos.",
        "categoria": "titulo",
        "raridade": "epica",
        "preco_creditos": 350,
        "token_key": "pioneiro",
    },
    {
        "slug": "mentor",
        "nome": "Mentor",
        "descricao": "Título nobre para quem eleva toda a comunidade.",
        "categoria": "titulo",
        "raridade": "lendaria",
        "preco_creditos": 700,
        "token_key": "mentor",
    },
)


def upgrade() -> None:
    op.create_table(
        "cosmeticos",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("nome", sa.String(length=100), nullable=False),
        sa.Column("descricao", sa.String(length=255), nullable=False),
        sa.Column("categoria", sa.String(length=20), nullable=False),
        sa.Column("raridade", sa.String(length=20), nullable=False),
        sa.Column("preco_creditos", sa.Integer(), nullable=False),
        sa.Column("token_key", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "categoria IN ('moldura', 'capa', 'efeito', 'titulo')",
            name="ck_cosmeticos_categoria",
        ),
        sa.CheckConstraint(
            "raridade IN ('comum', 'rara', 'epica', 'lendaria')",
            name="ck_cosmeticos_raridade",
        ),
        sa.CheckConstraint(
            "preco_creditos >= 0",
            name="ck_cosmeticos_preco_non_negative",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_index(op.f("ix_cosmeticos_slug"), "cosmeticos", ["slug"], unique=True)
    op.create_index(op.f("ix_cosmeticos_categoria"), "cosmeticos", ["categoria"])

    op.create_table(
        "usuario_cosmeticos",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("cosmetico_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "purchased_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["cosmetico_id"], ["cosmeticos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "cosmetico_id", name="uq_usuario_cosmeticos_user_item"),
    )
    op.create_index(op.f("ix_usuario_cosmeticos_user_id"), "usuario_cosmeticos", ["user_id"])
    op.create_index(
        op.f("ix_usuario_cosmeticos_cosmetico_id"), "usuario_cosmeticos", ["cosmetico_id"]
    )

    op.create_table(
        "usuario_equipamentos",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("categoria", sa.String(length=20), nullable=False),
        sa.Column("cosmetico_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "equipped_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "categoria IN ('moldura', 'capa', 'efeito', 'titulo')",
            name="ck_usuario_equipamentos_categoria",
        ),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["cosmetico_id"], ["cosmeticos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "categoria", name="uq_usuario_equipamentos_user_categoria"),
    )
    op.create_index(op.f("ix_usuario_equipamentos_user_id"), "usuario_equipamentos", ["user_id"])

    _seed_cosmeticos()


def _seed_cosmeticos() -> None:
    bind = op.get_bind()
    cosmeticos_table = sa.table(
        "cosmeticos",
        sa.column("id", fastapi_users_db_sqlalchemy.generics.GUID()),
        sa.column("slug", sa.String()),
        sa.column("nome", sa.String()),
        sa.column("descricao", sa.String()),
        sa.column("categoria", sa.String()),
        sa.column("raridade", sa.String()),
        sa.column("preco_creditos", sa.Integer()),
        sa.column("token_key", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )
    now = datetime.now(UTC)
    for item in SEED_COSMETICOS:
        slug = str(item["slug"])
        existing = bind.execute(
            sa.text("SELECT 1 FROM cosmeticos WHERE slug = :slug"),
            {"slug": slug},
        ).first()
        if existing is not None:
            continue
        bind.execute(
            cosmeticos_table.insert().values(
                id=uuid.uuid5(_SEED_NAMESPACE, slug),
                slug=slug,
                nome=str(item["nome"]),
                descricao=str(item["descricao"]),
                categoria=str(item["categoria"]),
                raridade=str(item["raridade"]),
                preco_creditos=int(item["preco_creditos"]),
                token_key=str(item["token_key"]),
                created_at=now,
            )
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_usuario_equipamentos_user_id"), table_name="usuario_equipamentos")
    op.drop_table("usuario_equipamentos")

    op.drop_index(op.f("ix_usuario_cosmeticos_cosmetico_id"), table_name="usuario_cosmeticos")
    op.drop_index(op.f("ix_usuario_cosmeticos_user_id"), table_name="usuario_cosmeticos")
    op.drop_table("usuario_cosmeticos")

    op.drop_index(op.f("ix_cosmeticos_categoria"), table_name="cosmeticos")
    op.drop_index(op.f("ix_cosmeticos_slug"), table_name="cosmeticos")
    op.drop_table("cosmeticos")
