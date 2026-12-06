"""Publicações automáticas de atividades da plataforma."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.social.models import (
    Post,
    PostAuthorType,
    PostEventType,
    PostType,
    PostVisibility,
)


async def create_activity_post(
    session: AsyncSession,
    *,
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
        post_type=PostType(event_type.value),
        content=content,
        project_id=project_id,
        visibility=PostVisibility.PROJECT if project_id is not None else PostVisibility.PUBLIC,
        event_type=event_type,
        event_id=event_id,
    )
    try:
        async with session.begin_nested():
            session.add(post)
            await session.flush()
    except IntegrityError:
        return None
    return post
