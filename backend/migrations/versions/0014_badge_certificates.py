"""badges: escopo por projeto e certificados assinados

Revision ID: 0014_badge_certificates
Revises: 0013_work_session_hours_index
Create Date: 2026-12-04 01:40:00.000000

Conquistas passam a poder pertencer a um projeto (``board_id``) e a registrar
quem as criou. Cada concessão recebe uma assinatura Ed25519 e os metadados da
chave, permitindo verificar o certificado do usuário.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0014_badge_certificates"
down_revision: str | Sequence[str] | None = "0013_work_session_hours_index"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _add_badge_columns() -> None:
    op.add_column(
        "badges",
        sa.Column(
            "board_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=True,
        ),
    )
    op.add_column(
        "badges",
        sa.Column(
            "created_by_id",
            fastapi_users_db_sqlalchemy.generics.GUID(),
            nullable=True,
        ),
    )


def _add_badge_foreign_keys() -> None:
    op.create_foreign_key(
        "fk_badges_board_id",
        "badges",
        "boards",
        ["board_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_badges_created_by_id",
        "badges",
        "usuarios",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("badges", recreate="always") as batch:
            batch.add_column(
                sa.Column(
                    "board_id",
                    fastapi_users_db_sqlalchemy.generics.GUID(),
                    nullable=True,
                )
            )
            batch.add_column(
                sa.Column(
                    "created_by_id",
                    fastapi_users_db_sqlalchemy.generics.GUID(),
                    nullable=True,
                )
            )
            batch.drop_constraint("uq_badges_name", type_="unique")
            batch.create_foreign_key(
                "fk_badges_board_id", "boards", ["board_id"], ["id"], ondelete="CASCADE"
            )
            batch.create_foreign_key(
                "fk_badges_created_by_id",
                "usuarios",
                ["created_by_id"],
                ["id"],
                ondelete="SET NULL",
            )
    else:
        _add_badge_columns()
        op.drop_constraint("uq_badges_name", "badges", type_="unique")
        _add_badge_foreign_keys()

    op.create_index("ix_badges_board_id", "badges", ["board_id"])
    op.create_index("uq_badges_board_name", "badges", ["board_id", "name"], unique=True)
    op.create_index(
        "uq_badges_global_name",
        "badges",
        ["name"],
        unique=True,
        postgresql_where=sa.text("board_id IS NULL"),
        sqlite_where=sa.text("board_id IS NULL"),
    )

    op.add_column("user_badges", sa.Column("signature", sa.Text(), nullable=True))
    op.add_column(
        "user_badges", sa.Column("signature_algorithm", sa.String(length=20), nullable=True)
    )
    op.add_column("user_badges", sa.Column("signature_key_id", sa.String(length=32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("user_badges") as batch:
        batch.drop_column("signature_key_id")
        batch.drop_column("signature_algorithm")
        batch.drop_column("signature")

    op.drop_index("uq_badges_global_name", table_name="badges")
    op.drop_index("uq_badges_board_name", table_name="badges")
    op.drop_index("ix_badges_board_id", table_name="badges")

    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("badges", recreate="always") as batch:
            batch.drop_constraint("fk_badges_created_by_id", type_="foreignkey")
            batch.drop_constraint("fk_badges_board_id", type_="foreignkey")
            batch.drop_column("created_by_id")
            batch.drop_column("board_id")
            batch.create_unique_constraint("uq_badges_name", ["name"])
    else:
        op.drop_constraint("fk_badges_created_by_id", "badges", type_="foreignkey")
        op.drop_constraint("fk_badges_board_id", "badges", type_="foreignkey")
        op.drop_column("badges", "created_by_id")
        op.drop_column("badges", "board_id")
        op.create_unique_constraint("uq_badges_name", "badges", ["name"])
