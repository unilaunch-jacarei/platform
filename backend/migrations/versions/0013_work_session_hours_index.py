"""work sessions: índice para consolidação de horas por usuário e projeto

Revision ID: 0013_work_session_hours_index
Revises: 0012_time_entries
Create Date: 2026-12-04 01:05:00.000000

A consolidação soma as sessões encerradas por usuário e quadro. O índice
composto cobre exatamente esse filtro (``user_id`` + ``board_id`` +
``ended_at IS NOT NULL``) e evita varredura nas consultas do dashboard.
"""

from typing import Sequence

from alembic import op

revision: str = "0013_work_session_hours_index"
down_revision: str | Sequence[str] | None = "0012_time_entries"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_work_sessions_user_board_ended",
        "work_sessions",
        ["user_id", "board_id", "ended_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_work_sessions_user_board_ended", table_name="work_sessions")
