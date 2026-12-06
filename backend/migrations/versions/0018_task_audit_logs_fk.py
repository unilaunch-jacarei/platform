"""task_audit_logs: FK de task_id com ON DELETE SET NULL no SQLite

Revision ID: 0018_task_audit_logs_fk
Revises: 0017_feed_indexes
Create Date: 2026-12-06 16:30:00.000000

A migração ``0009_preserve_task_audit_logs`` troca a FK de ``task_id`` para
``ON DELETE SET NULL`` no Postgres, mas no SQLite o ``batch_alter_table`` só
altera a nulabilidade e mantém a FK antiga com ``CASCADE``. Isso apagaria o
histórico de auditoria quando a tarefa fosse removida. Esta revisão recria a
tabela apenas no SQLite para alinhar a FK ao modelo; no Postgres nada é feito,
pois a 0009 já deixou a FK correta.
"""

from typing import Sequence

from alembic import op
from sqlalchemy import ForeignKeyConstraint, MetaData, Table

revision: str = "0018_task_audit_logs_fk"
down_revision: str | Sequence[str] | None = "0017_feed_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _recreate_task_fk(*, ondelete: str) -> None:
    """Recria a tabela no SQLite com a FK de ``task_id`` desejada."""
    table = Table("task_audit_logs", MetaData(), autoload_with=op.get_bind())
    task_fk = next(
        constraint
        for constraint in table.constraints
        if isinstance(constraint, ForeignKeyConstraint)
        and [column.name for column in constraint.columns] == ["task_id"]
    )
    table.constraints.remove(task_fk)
    table.append_constraint(ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete=ondelete))

    with op.batch_alter_table(
        "task_audit_logs",
        copy_from=table,
        recreate="always",
    ):
        pass


def upgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        _recreate_task_fk(ondelete="SET NULL")


def downgrade() -> None:
    if op.get_bind().dialect.name == "sqlite":
        _recreate_task_fk(ondelete="CASCADE")
