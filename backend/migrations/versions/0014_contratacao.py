"""contratação: estado do Projeto, desafio/prazo, Vagas, Constraints e Candidaturas

Revision ID: 0014_contratacao
Revises: 0013_account_role
Create Date: 2026-12-21 15:00:00.000000

O Projeto ganha o Estado do Projeto (``contratando`` por padrão no lançamento),
``desafio`` e ``prazo_dias``. A Contratação cria as tabelas ``vagas``,
``constraints`` (1:1 com a Vaga) e ``candidaturas`` com unicidade
candidato × vaga (uma Candidatura por pessoa por Vaga).
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0014_contratacao"
down_revision: str | Sequence[str] | None = "0013_account_role"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("boards") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "estado",
                    sa.String(length=20),
                    nullable=False,
                    server_default=sa.text("'contratando'"),
                )
            )
            batch_op.add_column(sa.Column("desafio", sa.Text(), nullable=True))
            batch_op.add_column(sa.Column("prazo_dias", sa.Integer(), nullable=True))
            batch_op.create_check_constraint(
                "ck_boards_estado",
                "estado IN ('contratando', 'em_andamento', 'concluido')",
            )
    else:
        op.add_column(
            "boards",
            sa.Column(
                "estado",
                sa.String(length=20),
                nullable=False,
                server_default=sa.text("'contratando'"),
            ),
        )
        op.add_column("boards", sa.Column("desafio", sa.Text(), nullable=True))
        op.add_column("boards", sa.Column("prazo_dias", sa.Integer(), nullable=True))
        op.create_check_constraint(
            "ck_boards_estado",
            "boards",
            "estado IN ('contratando', 'em_andamento', 'concluido')",
        )

    op.create_table(
        "vagas",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("titulo", sa.String(length=255), nullable=False),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("quantidade_pessoas", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("pagamento_por_hora", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("desafio", sa.Text(), nullable=True),
        sa.Column("prazo_dias", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_vagas_board_id"), "vagas", ["board_id"])

    op.create_table(
        "constraints",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("vaga_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "tipo",
            sa.String(length=40),
            nullable=False,
            server_default=sa.text("'outra'"),
        ),
        sa.Column("descricao", sa.Text(), nullable=True),
        sa.Column("horas_por_dia", sa.Integer(), nullable=True),
        sa.Column("horario_inicio", sa.String(length=5), nullable=True),
        sa.Column("horario_fim", sa.String(length=5), nullable=True),
        sa.Column("dias_semana", sa.String(length=100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "tipo IN ('dedicacao_exclusiva_horas_dia', 'horario_fixo', 'outra')",
            name="ck_constraints_tipo",
        ),
        sa.ForeignKeyConstraint(["vaga_id"], ["vagas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_constraints_vaga_id"), "constraints", ["vaga_id"], unique=True)

    op.create_table(
        "candidaturas",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("vaga_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("candidato_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("mensagem", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default=sa.text("'pendente'"),
        ),
        sa.Column(
            "selecionada_por_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=True,
        ),
        sa.Column("selecionada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pendente', 'selecionada', 'rejeitada')",
            name="ck_candidaturas_status",
        ),
        sa.UniqueConstraint("vaga_id", "candidato_id", name="uq_candidaturas_vaga_candidato"),
        sa.ForeignKeyConstraint(["vaga_id"], ["vagas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["candidato_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["selecionada_por_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_candidaturas_vaga_id"), "candidaturas", ["vaga_id"])
    op.create_index(op.f("ix_candidaturas_candidato_id"), "candidaturas", ["candidato_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_candidaturas_candidato_id"), table_name="candidaturas")
    op.drop_index(op.f("ix_candidaturas_vaga_id"), table_name="candidaturas")
    op.drop_table("candidaturas")
    op.drop_index(op.f("ix_constraints_vaga_id"), table_name="constraints")
    op.drop_table("constraints")
    op.drop_index(op.f("ix_vagas_board_id"), table_name="vagas")
    op.drop_table("vagas")

    if _is_sqlite():
        with op.batch_alter_table("boards") as batch_op:
            batch_op.drop_constraint("ck_boards_estado", type_="check")
            batch_op.drop_column("prazo_dias")
            batch_op.drop_column("desafio")
            batch_op.drop_column("estado")
    else:
        op.drop_constraint("ck_boards_estado", "boards", type_="check")
        op.drop_column("boards", "prazo_dias")
        op.drop_column("boards", "desafio")
        op.drop_column("boards", "estado")
