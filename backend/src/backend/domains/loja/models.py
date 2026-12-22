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

CATEGORIAS_COSMETICO: tuple[str, ...] = ("moldura", "capa", "efeito", "titulo")
RARIDADES_COSMETICO: tuple[str, ...] = ("comum", "rara", "epica", "lendaria")

COSMETICO_PURCHASE_SOURCE_TYPE = "cosmetico_purchase"

# 16 Cosméticos iniciais (4 por categoria, preços entre 50 e 900 Créditos)
# Os slugs/token_keys correspondem exatamente às classes em `_cosmetics.css` (#192).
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


def utcnow() -> datetime:
    return datetime.now(UTC)


class Cosmetico(Base):
    """Item cosmético disponível na Loja para compra com Créditos."""

    __tablename__ = "cosmeticos"
    __table_args__ = (
        UniqueConstraint("slug", name="cosmeticos_slug_key"),
        CheckConstraint(
            "categoria IN ('moldura', 'capa', 'efeito', 'titulo')",
            name="ck_cosmeticos_categoria",
        ),
        CheckConstraint(
            "raridade IN ('comum', 'rara', 'epica', 'lendaria')",
            name="ck_cosmeticos_raridade",
        ),
        CheckConstraint(
            "preco_creditos >= 0",
            name="ck_cosmeticos_preco_non_negative",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    nome: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao: Mapped[str] = mapped_column(String(255), nullable=False)
    categoria: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    raridade: Mapped[str] = mapped_column(String(20), nullable=False)
    preco_creditos: Mapped[int] = mapped_column(Integer, nullable=False)
    token_key: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class UsuarioCosmetico(Base):
    """Inventário de Cosméticos adquiridos por um participante."""

    __tablename__ = "usuario_cosmeticos"
    __table_args__ = (
        UniqueConstraint("user_id", "cosmetico_id", name="uq_usuario_cosmeticos_user_item"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cosmetico_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("cosmeticos.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class UsuarioEquipamento(Base):
    """Slot equipado por categoria de Cosmético (1 por usuário por categoria)."""

    __tablename__ = "usuario_equipamentos"
    __table_args__ = (
        CheckConstraint(
            "categoria IN ('moldura', 'capa', 'efeito', 'titulo')",
            name="ck_usuario_equipamentos_categoria",
        ),
        UniqueConstraint("user_id", "categoria", name="uq_usuario_equipamentos_user_categoria"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    categoria: Mapped[str] = mapped_column(String(20), nullable=False)
    cosmetico_id: Mapped[uuid.UUID] = mapped_column(
        GUID(),
        ForeignKey("cosmeticos.id", ondelete="CASCADE"),
        nullable=False,
    )
    equipped_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
