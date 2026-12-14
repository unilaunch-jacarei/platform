"""área e tecnologias na Tarefa: catálogo normalizado e relação N:N

Revision ID: 0033_tecnologias_da_tarefa
Revises: 0032_ultima_movimentacao
Create Date: 2026-12-14 00:00:00.000000

A **Tarefa** ganha a **Área** opcional, que referencia o catálogo de áreas de
interesse já existente, e a relação N:N com o catálogo próprio de
**Tecnologias**. O catálogo de Tecnologias segue o padrão dos catálogos de
instituições e cursos: identificador estável, nome normalizado único, status,
referência de mesclagem e auditoria de revisão. O seed traz tecnologias comuns
já aprovadas para o formulário funcionar no primeiro uso. A relação tem
unicidade por par, exclusão em cascata ao apagar a **Tarefa** e índice por
**Tecnologia** além do índice por **Tarefa**. O downgrade é simétrico.
"""

import re
import unicodedata
import uuid
from typing import Sequence

import sqlalchemy as sa
from alembic import op
from fastapi_users_db_sqlalchemy.generics import GUID

revision: str = "0033_tecnologias_da_tarefa"
down_revision: str | Sequence[str] | None = "0032_ultima_movimentacao"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CATALOG_NAMESPACE = uuid.UUID("8c7bc184-f3d8-41ec-adb7-246953ff9347")

TECHNOLOGY_NAMES = (
    "Python",
    "Java",
    "JavaScript",
    "TypeScript",
    "Spring",
    "Spring Boot",
    "FastAPI",
    "Django",
    "Node.js",
    "React",
    "Angular",
    "Svelte",
    "SvelteKit",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "SQLite",
    "Docker",
    "Kubernetes",
    "AWS",
    "Git",
    "Linux",
    "HTML",
    "CSS",
    "Flutter",
)


def normalize_name(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    alphanumeric = re.sub(r"[^a-z0-9]+", " ", without_accents.casefold())
    return " ".join(alphanumeric.split())


def stable_id(kind: str, key: str) -> uuid.UUID:
    return uuid.uuid5(CATALOG_NAMESPACE, f"{kind}:{key}")


def timestamp_column(name: str) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )


def upgrade() -> None:
    technologies = op.create_table(
        "technologies",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("merged_into_id", GUID(), nullable=True),
        sa.Column("reviewed_by_id", GUID(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        timestamp_column("created_at"),
        timestamp_column("updated_at"),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'merged')",
            name="ck_technologies_status",
        ),
        sa.CheckConstraint(
            "merged_into_id IS NULL OR merged_into_id <> id",
            name="ck_technologies_not_self_merged",
        ),
        sa.ForeignKeyConstraint(["merged_into_id"], ["technologies.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["usuarios.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_name"),
    )
    op.create_index("ix_technologies_status", "technologies", ["status"])

    seed_rows = [
        {
            "id": stable_id("technology", normalize_name(name)),
            "name": name,
            "normalized_name": normalize_name(name),
            "status": "approved",
        }
        for name in TECHNOLOGY_NAMES
    ]
    op.get_bind().execute(sa.insert(technologies), seed_rows)

    recreate = "always" if op.get_context().dialect.name == "sqlite" else "auto"
    with op.batch_alter_table("tasks", recreate=recreate) as batch_op:
        batch_op.add_column(sa.Column("area_id", GUID(), nullable=True))
        batch_op.create_index("ix_tasks_area_id", ["area_id"])
        batch_op.create_foreign_key(
            "fk_tasks_area_id_interest_areas",
            "interest_areas",
            ["area_id"],
            ["id"],
            ondelete="RESTRICT",
        )

    op.create_table(
        "task_technologies",
        sa.Column("task_id", GUID(), nullable=False),
        sa.Column("technology_id", GUID(), nullable=False),
        timestamp_column("created_at"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["technology_id"], ["technologies.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("task_id", "technology_id"),
    )
    op.create_index("ix_task_technologies_task_id", "task_technologies", ["task_id"])
    op.create_index("ix_task_technologies_technology_id", "task_technologies", ["technology_id"])


def downgrade() -> None:
    op.drop_index("ix_task_technologies_technology_id", table_name="task_technologies")
    op.drop_index("ix_task_technologies_task_id", table_name="task_technologies")
    op.drop_table("task_technologies")

    recreate = "always" if op.get_context().dialect.name == "sqlite" else "auto"
    with op.batch_alter_table("tasks", recreate=recreate) as batch_op:
        batch_op.drop_constraint("fk_tasks_area_id_interest_areas", type_="foreignkey")
        batch_op.drop_index("ix_tasks_area_id")
        batch_op.drop_column("area_id")

    op.drop_index("ix_technologies_status", table_name="technologies")
    op.drop_table("technologies")
