"""feed social

Revision ID: 0020_feed_social
Revises: 0019_loja_cosmeticos
Create Date: 2026-12-21 21:00:00.000000

Cria as tabelas do feed social estilo Bluesky: ``social_posts`` (com vínculo
opcional a um Projeto/board), ``social_likes``, ``social_saves`` e
``social_comments`` (com ``parent_id`` opcional para respostas em thread).
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0020_feed_social"
down_revision: str | Sequence[str] | None = "0019_loja_cosmeticos"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "social_posts",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("author_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("board_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("content", sa.String(length=500), nullable=False),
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
            "length(content) >= 1 AND length(content) <= 500",
            name="ck_social_posts_content_length",
        ),
        sa.ForeignKeyConstraint(["author_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_social_posts_author_id"), "social_posts", ["author_id"])
    op.create_index(op.f("ix_social_posts_board_id"), "social_posts", ["board_id"])
    op.create_index(op.f("ix_social_posts_created_at"), "social_posts", ["created_at"])

    op.create_table(
        "social_likes",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["post_id"], ["social_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_social_likes_post_user"),
    )
    op.create_index(op.f("ix_social_likes_post_id"), "social_likes", ["post_id"])
    op.create_index(op.f("ix_social_likes_user_id"), "social_likes", ["user_id"])

    op.create_table(
        "social_saves",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["post_id"], ["social_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_social_saves_post_user"),
    )
    op.create_index(op.f("ix_social_saves_post_id"), "social_saves", ["post_id"])
    op.create_index(op.f("ix_social_saves_user_id"), "social_saves", ["user_id"])

    op.create_table(
        "social_comments",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("parent_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("author_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("content", sa.String(length=500), nullable=False),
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
            "length(content) >= 1 AND length(content) <= 500",
            name="ck_social_comments_content_length",
        ),
        sa.ForeignKeyConstraint(["post_id"], ["social_posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["social_comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_social_comments_post_id"), "social_comments", ["post_id"])
    op.create_index(op.f("ix_social_comments_parent_id"), "social_comments", ["parent_id"])
    op.create_index(op.f("ix_social_comments_author_id"), "social_comments", ["author_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_social_comments_author_id"), table_name="social_comments")
    op.drop_index(op.f("ix_social_comments_parent_id"), table_name="social_comments")
    op.drop_index(op.f("ix_social_comments_post_id"), table_name="social_comments")
    op.drop_table("social_comments")

    op.drop_index(op.f("ix_social_saves_user_id"), table_name="social_saves")
    op.drop_index(op.f("ix_social_saves_post_id"), table_name="social_saves")
    op.drop_table("social_saves")

    op.drop_index(op.f("ix_social_likes_user_id"), table_name="social_likes")
    op.drop_index(op.f("ix_social_likes_post_id"), table_name="social_likes")
    op.drop_table("social_likes")

    op.drop_index(op.f("ix_social_posts_created_at"), table_name="social_posts")
    op.drop_index(op.f("ix_social_posts_board_id"), table_name="social_posts")
    op.drop_index(op.f("ix_social_posts_author_id"), table_name="social_posts")
    op.drop_table("social_posts")
