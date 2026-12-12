"""notificações: tabela, unicidade por evento e índices de leitura

Revision ID: 0024_notificacoes
Revises: 0022_dashboard_indicators
Create Date: 2026-12-12 00:00:00.000000

Cada notificação pertence ao destinatário e guarda o tipo, o instante, o estado
de leitura, o autor da ação, a contagem de eventos agregados e as referências ao
evento, ao quadro e à publicação de origem. O índice único parcial em
``(recipient_id, type, event_type, event_id)`` impede notificação duplicada e é
a chave que a curtida agregada incrementa; o índice parcial de não lidas serve ao
contador. As referências ao quadro e à publicação usam ``SET NULL`` para
preservar o item, e o destinatário usa ``CASCADE`` para apagar a lista junto da
conta.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0024_notificacoes"
down_revision: str | Sequence[str] | None = "0022_dashboard_indicators"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "notificacoes",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("recipient_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("actor_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("count", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("event_type", sa.String(length=20), nullable=True),
        sa.Column("event_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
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
            "type IN ('badge', 'comment', 'reply', 'like', 'task_assigned', 'task_completed')",
            name="ck_notificacoes_type",
        ),
        sa.CheckConstraint("count >= 1", name="ck_notificacoes_count"),
        sa.CheckConstraint(
            "(event_type IS NULL AND event_id IS NULL) "
            "OR (event_type IS NOT NULL AND event_id IS NOT NULL)",
            name="ck_notificacoes_event_consistency",
        ),
        sa.ForeignKeyConstraint(["recipient_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_notificacoes_recipient_created_at",
        "notificacoes",
        ["recipient_id", "created_at"],
    )
    op.create_index(
        "ix_notificacoes_recipient_unread",
        "notificacoes",
        ["recipient_id"],
        postgresql_where=sa.text("read_at IS NULL"),
        sqlite_where=sa.text("read_at IS NULL"),
    )
    op.create_index(
        "uq_notificacoes_recipient_type_event",
        "notificacoes",
        ["recipient_id", "type", "event_type", "event_id"],
        unique=True,
        postgresql_where=sa.text("event_id IS NOT NULL"),
        sqlite_where=sa.text("event_id IS NOT NULL"),
    )
    op.create_index("ix_notificacoes_actor_id", "notificacoes", ["actor_id"])
    op.create_index("ix_notificacoes_board_id", "notificacoes", ["board_id"])
    op.create_index("ix_notificacoes_post_id", "notificacoes", ["post_id"])


def downgrade() -> None:
    op.drop_index("ix_notificacoes_post_id", table_name="notificacoes")
    op.drop_index("ix_notificacoes_board_id", table_name="notificacoes")
    op.drop_index("ix_notificacoes_actor_id", table_name="notificacoes")
    op.drop_index("uq_notificacoes_recipient_type_event", table_name="notificacoes")
    op.drop_index("ix_notificacoes_recipient_unread", table_name="notificacoes")
    op.drop_index("ix_notificacoes_recipient_created_at", table_name="notificacoes")
    op.drop_table("notificacoes")
