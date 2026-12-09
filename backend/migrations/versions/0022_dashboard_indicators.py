"""dashboard: conclusão de tarefas e índices dos indicadores

Revision ID: 0022_dashboard_indicators
Revises: 0021_post_visibility
Create Date: 2026-12-09 00:00:00.000000

O Dashboard conta tarefas concluídas por período e agrega horas e badges por
usuário. A coluna ``completed_at`` guarda quando a tarefa entrou na coluna de
conclusão, e os índices compostos cobrem os filtros e ordenações do read model.
"""

from typing import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022_dashboard_indicators"
down_revision: str | Sequence[str] | None = "0021_post_visibility"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE tasks SET completed_at = updated_at "
            "WHERE completed_at IS NULL AND column_id IN "
            "(SELECT id FROM board_columns WHERE status = 'done')"
        )
    )
    op.create_index(
        "ix_tasks_assignee_completed",
        "tasks",
        ["assignee_id", "completed_at"],
    )
    op.create_index(
        "ix_work_sessions_user_ended",
        "work_sessions",
        ["user_id", "ended_at"],
    )
    op.create_index(
        "ix_user_badges_user_awarded",
        "user_badges",
        ["user_id", "awarded_at"],
    )
    op.create_index(
        "ix_task_audit_logs_user_created",
        "task_audit_logs",
        ["user_id", "created_at"],
    )
    op.create_index(
        "ix_posts_user_created",
        "posts",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_posts_user_created", table_name="posts")
    op.drop_index("ix_task_audit_logs_user_created", table_name="task_audit_logs")
    op.drop_index("ix_user_badges_user_awarded", table_name="user_badges")
    op.drop_index("ix_work_sessions_user_ended", table_name="work_sessions")
    op.drop_index("ix_tasks_assignee_completed", table_name="tasks")
    op.drop_column("tasks", "completed_at")
