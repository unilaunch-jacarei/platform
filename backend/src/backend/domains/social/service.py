"""Publicações automáticas de atividades da plataforma."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.social.models import (
    Post,
    PostAuthorType,
    PostEventType,
    PostType,
)


async def create_activity_post(
    session: AsyncSession,
    *,
    post_type: PostType,
    event_type: PostEventType,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    content: str,
    project_id: uuid.UUID | None = None,
) -> Post | None:
    """Cria (uma única vez) a publicação de um evento de atividade.

    Não faz commit: o chamador deve commitar junto da operação de origem.
    Retorna ``None`` quando o evento já gerou publicação.
    """
    existing = await session.scalar(
        select(Post.id).where(Post.event_type == event_type, Post.event_id == event_id)
    )
    if existing is not None:
        return None

    post = Post(
        user_id=user_id,
        author_type=PostAuthorType.SYSTEM,
        post_type=post_type,
        content=content,
        project_id=project_id,
        event_type=event_type,
        event_id=event_id,
    )
    session.add(post)
    return post
