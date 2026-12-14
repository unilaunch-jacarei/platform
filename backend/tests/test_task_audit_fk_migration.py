import sqlite3
import uuid
from pathlib import Path

from migration_helpers import run_alembic


def _task_fk_ondelete(connection: sqlite3.Connection) -> str:
    for row in connection.execute("PRAGMA foreign_key_list('task_audit_logs')"):
        if row[2] == "tasks" and row[3] == "task_id":
            return row[6]
    raise AssertionError("FK de task_id não encontrada")


def test_fk_de_task_id_preserva_auditoria_no_sqlite(tmp_path: Path) -> None:
    database = tmp_path / "audit.db"
    run_alembic(database, "upgrade", "0017_feed_indexes")

    row_id = str(uuid.uuid4())
    with sqlite3.connect(database) as connection:
        assert _task_fk_ondelete(connection) == "CASCADE"
        connection.execute(
            "INSERT INTO task_audit_logs (id, task_id, user_id, action, task_title) "
            "VALUES (?, ?, ?, ?, ?)",
            (row_id, str(uuid.uuid4()), str(uuid.uuid4()), "created", "Tarefa"),
        )
        connection.commit()

    run_alembic(database, "upgrade", "head")

    with sqlite3.connect(database) as connection:
        assert _task_fk_ondelete(connection) == "SET NULL"
        rows = [row[0] for row in connection.execute("SELECT id FROM task_audit_logs")]
        assert rows == [row_id]

    run_alembic(database, "downgrade", "0017_feed_indexes")

    with sqlite3.connect(database) as connection:
        assert _task_fk_ondelete(connection) == "CASCADE"
        assert connection.execute("SELECT count(*) FROM task_audit_logs").fetchone()[0] == 1
