"""creditos e raridade de badges

Revision ID: 0018_creditos_e_badges
Revises: 0017_presenca_viva
Create Date: 2026-12-21 19:50:00.000000

Adiciona ``raridade`` e ``credit_reward`` em ``badges``, ``is_pinned`` em
``user_badges``, cria a tabela de ledger idempotente ``credit_ledger`` e faz o
backfill das Badges já concedidas.
"""

import uuid
from datetime import UTC, datetime
from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0018_creditos_e_badges"
down_revision: str | Sequence[str] | None = "0017_presenca_viva"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _is_sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def upgrade() -> None:
    if _is_sqlite():
        with op.batch_alter_table("badges") as batch_op:
            batch_op.add_column(
                sa.Column("raridade", sa.String(length=20), server_default="comum", nullable=False)
            )
            batch_op.add_column(
                sa.Column("credit_reward", sa.Integer(), server_default="50", nullable=False)
            )
            batch_op.create_check_constraint(
                "ck_badges_raridade",
                "raridade IN ('comum', 'rara', 'epica', 'lendaria')",
            )
            batch_op.create_check_constraint(
                "ck_badges_credit_reward_non_negative",
                "credit_reward >= 0",
            )

        with op.batch_alter_table("user_badges") as batch_op:
            batch_op.add_column(
                sa.Column("is_pinned", sa.Boolean(), server_default=sa.false(), nullable=False)
            )
    else:
        op.add_column(
            "badges",
            sa.Column("raridade", sa.String(length=20), server_default="comum", nullable=False),
        )
        op.add_column(
            "badges",
            sa.Column("credit_reward", sa.Integer(), server_default="50", nullable=False),
        )
        op.create_check_constraint(
            "ck_badges_raridade",
            "badges",
            "raridade IN ('comum', 'rara', 'epica', 'lendaria')",
        )
        op.create_check_constraint(
            "ck_badges_credit_reward_non_negative",
            "badges",
            "credit_reward >= 0",
        )
        op.add_column(
            "user_badges",
            sa.Column("is_pinned", sa.Boolean(), server_default=sa.false(), nullable=False),
        )

    op.create_table(
        "credit_ledger",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("source_id", sa.String(length=120), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint("delta != 0", name="ck_credit_ledger_delta_nonzero"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "source_type", "source_id", name="uq_credit_ledger_source"),
    )
    op.create_index(op.f("ix_credit_ledger_user_id"), "credit_ledger", ["user_id"])

    _backfill_badge_credits()


def _backfill_badge_credits() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT ub.id, ub.user_id, ub.awarded_at, b.name, b.credit_reward
            FROM user_badges ub
            JOIN badges b ON b.id = ub.badge_id
            """
        )
    ).fetchall()

    credit_ledger_table = sa.table(
        "credit_ledger",
        sa.column("id", fastapi_users_db_sqlalchemy.generics.GUID()),
        sa.column("user_id", fastapi_users_db_sqlalchemy.generics.GUID()),
        sa.column("delta", sa.Integer()),
        sa.column("source_type", sa.String()),
        sa.column("source_id", sa.String()),
        sa.column("description", sa.String()),
        sa.column("created_at", sa.DateTime(timezone=True)),
    )

    for ub_id, user_id, awarded_at, badge_name, credit_reward in rows:
        amount = int(credit_reward or 0)
        if amount <= 0:
            continue
        source_id = str(ub_id)
        existing = bind.execute(
            sa.text(
                """
                SELECT 1 FROM credit_ledger
                WHERE user_id = :user_id
                  AND source_type = 'badge_award'
                  AND source_id = :source_id
                """
            ),
            {"user_id": str(user_id), "source_id": source_id},
        ).first()
        if existing is not None:
            continue
        description = f"Badge conquistada: {badge_name}"[:255]
        if isinstance(awarded_at, str):
            created_at = datetime.fromisoformat(awarded_at.replace("Z", "+00:00"))
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=UTC)
        elif isinstance(awarded_at, datetime):
            created_at = (
                awarded_at if awarded_at.tzinfo is not None else awarded_at.replace(tzinfo=UTC)
            )
        else:
            created_at = datetime.now(UTC)

        bind.execute(
            credit_ledger_table.insert().values(
                id=uuid.uuid4(),
                user_id=uuid.UUID(str(user_id)) if not isinstance(user_id, uuid.UUID) else user_id,
                delta=amount,
                source_type="badge_award",
                source_id=source_id,
                description=description,
                created_at=created_at,
            )
        )


def downgrade() -> None:
    op.drop_index(op.f("ix_credit_ledger_user_id"), table_name="credit_ledger")
    op.drop_table("credit_ledger")

    if _is_sqlite():
        with op.batch_alter_table("user_badges") as batch_op:
            batch_op.drop_column("is_pinned")

        with op.batch_alter_table("badges") as batch_op:
            batch_op.drop_constraint("ck_badges_credit_reward_non_negative", type_="check")
            batch_op.drop_constraint("ck_badges_raridade", type_="check")
            batch_op.drop_column("credit_reward")
            batch_op.drop_column("raridade")
    else:
        op.drop_column("user_badges", "is_pinned")
        op.drop_constraint("ck_badges_credit_reward_non_negative", "badges", type_="check")
        op.drop_constraint("ck_badges_raridade", "badges", type_="check")
        op.drop_column("badges", "credit_reward")
        op.drop_column("badges", "raridade")
