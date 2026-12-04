"""badges: catálogo de conquistas e concessões aos usuários

Revision ID: 0011_badges
Revises: 0010_companion
Create Date: 2026-12-03 23:10:00.000000

As conquistas podem ser automáticas (critério mensurável, como horas
trabalhadas) ou por mérito (concessão manual do moderador com justificativa).
``user_badges`` registra quando cada usuário obteve a conquista e, no caso de
mérito, quem concedeu e por quê.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0011_badges"
down_revision: str | Sequence[str] | None = "0010_companion"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "badges",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(length=64), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("grant_type", sa.String(length=20), server_default="automatic", nullable=False),
        sa.Column("criteria_type", sa.String(length=30), nullable=True),
        sa.Column("criteria_value", sa.Integer(), nullable=True),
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
        sa.CheckConstraint("grant_type IN ('automatic', 'merit')", name="ck_badges_grant_type"),
        sa.CheckConstraint(
            "criteria_type IS NULL OR criteria_type IN ('hours_worked')",
            name="ck_badges_criteria_type",
        ),
        sa.CheckConstraint(
            "(grant_type = 'automatic' AND criteria_type IS NOT NULL "
            "AND criteria_value IS NOT NULL AND criteria_value > 0) "
            "OR (grant_type = 'merit' AND criteria_type IS NULL "
            "AND criteria_value IS NULL)",
            name="ck_badges_criteria_consistency",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_badges_name"),
    )

    op.create_table(
        "user_badges",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("badge_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("awarded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "awarded_by_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=True,
        ),
        sa.Column("justification", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["badge_id"], ["badges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["awarded_by_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "badge_id", name="uq_user_badges_user_badge"),
    )
    op.create_index(op.f("ix_user_badges_user_id"), "user_badges", ["user_id"])
    op.create_index(op.f("ix_user_badges_badge_id"), "user_badges", ["badge_id"])
    op.create_index(op.f("ix_user_badges_awarded_at"), "user_badges", ["awarded_at"])
    op.create_index(op.f("ix_user_badges_awarded_by_id"), "user_badges", ["awarded_by_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_user_badges_awarded_by_id"), table_name="user_badges")
    op.drop_index(op.f("ix_user_badges_awarded_at"), table_name="user_badges")
    op.drop_index(op.f("ix_user_badges_badge_id"), table_name="user_badges")
    op.drop_index(op.f("ix_user_badges_user_id"), table_name="user_badges")
    op.drop_table("user_badges")
    op.drop_table("badges")
