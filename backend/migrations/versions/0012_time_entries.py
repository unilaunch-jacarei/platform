"""ponto: registros de trabalho iniciados e encerrados pelo site

Revision ID: 0012_time_entries
Revises: 0011_badges
Create Date: 2026-12-03 22:45:00.000000

O registro de ponto guarda o intervalo autoritativo de trabalho por projeto.
O índice parcial garante um único registro em aberto por usuário, permitindo
que o navegador reenvie o início sem duplicar a marcação.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0012_time_entries"
down_revision: str | Sequence[str] | None = "0011_badges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "time_entries",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), server_default="0", nullable=False),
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
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_time_entries_user_id"), "time_entries", ["user_id"])
    op.create_index(op.f("ix_time_entries_board_id"), "time_entries", ["board_id"])
    op.create_index(op.f("ix_time_entries_started_at"), "time_entries", ["started_at"])
    op.create_index(
        "uq_time_entries_open_user",
        "time_entries",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
        sqlite_where=sa.text("ended_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_time_entries_open_user", table_name="time_entries")
    op.drop_index(op.f("ix_time_entries_started_at"), table_name="time_entries")
    op.drop_index(op.f("ix_time_entries_board_id"), table_name="time_entries")
    op.drop_index(op.f("ix_time_entries_user_id"), table_name="time_entries")
    op.drop_table("time_entries")
