"""social: publicações, comentários, curtidas e salvamentos do feed

Revision ID: 0016_social_feed
Revises: 0015_badge_appearance
Create Date: 2026-12-05 15:47:00.000000

O feed distingue publicações escritas por usuários de atividades registradas
pela plataforma. Cada publicação tem vínculo opcional com um projeto e, quando
automática, aponta para o evento de origem. Curtidas e salvamentos são únicos
por usuário e publicação, e os comentários admitem um nível de resposta no MVP.
"""

from typing import Sequence

import fastapi_users_db_sqlalchemy.generics
import sqlalchemy as sa
from alembic import op

revision: str = "0016_social_feed"
down_revision: str | Sequence[str] | None = "0015_badge_appearance"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "posts",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("author_type", sa.String(length=10), server_default="user", nullable=False),
        sa.Column("post_type", sa.String(length=12), server_default="status", nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("project_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("event_type", sa.String(length=12), nullable=True),
        sa.Column("event_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("is_edited", sa.Boolean(), nullable=False),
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
        sa.CheckConstraint("author_type IN ('user', 'system')", name="ck_posts_author_type"),
        sa.CheckConstraint(
            "post_type IN ('status', 'task', 'badge', 'project', 'validation')",
            name="ck_posts_post_type",
        ),
        sa.CheckConstraint(
            "event_type IS NULL OR event_type IN ('task', 'badge', 'project', 'validation')",
            name="ck_posts_event_type",
        ),
        sa.CheckConstraint(
            "(event_type IS NULL AND event_id IS NULL) "
            "OR (event_type IS NOT NULL AND event_id IS NOT NULL)",
            name="ck_posts_event_consistency",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["boards.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_posts_user_id"), "posts", ["user_id"])
    op.create_index(op.f("ix_posts_project_id"), "posts", ["project_id"])
    op.create_index(op.f("ix_posts_created_at"), "posts", ["created_at"])

    op.create_table(
        "comments",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("author_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("parent_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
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
        sa.ForeignKeyConstraint(["author_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["comments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_comments_post_id"), "comments", ["post_id"])
    op.create_index(op.f("ix_comments_author_id"), "comments", ["author_id"])
    op.create_index(op.f("ix_comments_parent_id"), "comments", ["parent_id"])

    op.create_table(
        "post_likes",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_post_likes_post_user"),
    )
    op.create_index(op.f("ix_post_likes_post_id"), "post_likes", ["post_id"])
    op.create_index(op.f("ix_post_likes_user_id"), "post_likes", ["user_id"])

    op.create_table(
        "post_bookmarks",
        sa.Column("id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("post_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column("user_id", fastapi_users_db_sqlalchemy.generics.GUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["usuarios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "user_id", name="uq_post_bookmarks_post_user"),
    )
    op.create_index(op.f("ix_post_bookmarks_post_id"), "post_bookmarks", ["post_id"])
    op.create_index(op.f("ix_post_bookmarks_user_id"), "post_bookmarks", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_post_bookmarks_user_id"), table_name="post_bookmarks")
    op.drop_index(op.f("ix_post_bookmarks_post_id"), table_name="post_bookmarks")
    op.drop_table("post_bookmarks")
    op.drop_index(op.f("ix_post_likes_user_id"), table_name="post_likes")
    op.drop_index(op.f("ix_post_likes_post_id"), table_name="post_likes")
    op.drop_table("post_likes")
    op.drop_index(op.f("ix_comments_parent_id"), table_name="comments")
    op.drop_index(op.f("ix_comments_author_id"), table_name="comments")
    op.drop_index(op.f("ix_comments_post_id"), table_name="comments")
    op.drop_table("comments")
    op.drop_index(op.f("ix_posts_created_at"), table_name="posts")
    op.drop_index(op.f("ix_posts_project_id"), table_name="posts")
    op.drop_index(op.f("ix_posts_user_id"), table_name="posts")
    op.drop_table("posts")
