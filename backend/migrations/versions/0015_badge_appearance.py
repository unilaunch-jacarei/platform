"""Persiste a raridade e o relevo SVG das conquistas."""

import sqlalchemy as sa
from alembic import op

revision = "0015_badge_appearance"
down_revision = "0014_badge_certificates"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "badges",
        sa.Column(
            "tier",
            sa.String(12),
            sa.CheckConstraint("tier IN ('common', 'rare', 'legendary')", name="ck_badges_tier"),
            server_default="common",
            nullable=False,
        ),
    )
    op.add_column("badges", sa.Column("relief_svg", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("badges", "relief_svg")
    op.drop_column("badges", "tier")
