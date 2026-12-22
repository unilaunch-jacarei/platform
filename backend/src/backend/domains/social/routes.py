import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.social.manager import social_manager
from backend.domains.social.schemas import (
    SocialCommentCreate,
    SocialCommentRead,
    SocialFeedFilter,
    SocialFeedRead,
    SocialHistoryRead,
    SocialPostCreate,
    SocialPostInteractionRead,
    SocialPostRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

social_router = APIRouter(prefix="/social", tags=["social"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@social_router.get("/posts", response_model=SocialFeedRead)
async def list_social_posts(
    current_user: CurrentUser,
    session: DatabaseSession,
    filtro: SocialFeedFilter = Query(default="tudo"),
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> SocialFeedRead:
    """Lista publicações visíveis com filtro de aba e limite."""
    return await social_manager.list_feed(session, current_user, filtro=filtro, limit=limit)


@social_router.get("/posts/history", response_model=SocialHistoryRead)
async def list_social_history(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    page: Annotated[int, Query(ge=1)] = 1,
) -> SocialHistoryRead:
    """Lista as publicações próprias visíveis no Currículo Vivo."""
    return await social_manager.list_history(session, current_user, limit=limit, page=page)


@social_router.post("/posts", response_model=SocialPostRead, status_code=status.HTTP_201_CREATED)
async def create_social_post(
    data: SocialPostCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialPostRead:
    """Publica um texto curto, opcionalmente vinculado a um Projeto."""
    return await social_manager.create_post(
        session,
        current_user,
        content=data.content,
        board_id=data.board_id,
    )


@social_router.get("/posts/{post_id}", response_model=SocialPostRead)
async def read_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    response: Response,
) -> SocialPostRead:
    """Resolve uma publicação visível, independentemente da página do feed."""
    response.headers["Cache-Control"] = "private, no-store"
    return await social_manager.read_post(session, current_user, post_id)


@social_router.delete("/posts/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Exclui uma publicação (somente autor ou Moderador)."""
    await social_manager.delete_post(session, current_user, post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@social_router.post("/posts/{post_id}/like", response_model=SocialPostInteractionRead)
async def like_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialPostInteractionRead:
    """Curtida idempotente do participante autenticado."""
    return await social_manager.like_post(session, current_user, post_id)


@social_router.delete("/posts/{post_id}/like", response_model=SocialPostInteractionRead)
async def unlike_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialPostInteractionRead:
    """Remove a curtida do participante autenticado (idempotente)."""
    return await social_manager.unlike_post(session, current_user, post_id)


@social_router.post("/posts/{post_id}/save", response_model=SocialPostInteractionRead)
async def save_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialPostInteractionRead:
    """Salva a publicação na aba Salvos (idempotente)."""
    return await social_manager.save_post(session, current_user, post_id)


@social_router.delete("/posts/{post_id}/save", response_model=SocialPostInteractionRead)
async def unsave_social_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialPostInteractionRead:
    """Remove a publicação dos Salvos (idempotente)."""
    return await social_manager.unsave_post(session, current_user, post_id)


@social_router.get("/posts/{post_id}/comments", response_model=list[SocialCommentRead])
async def list_social_comments(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[SocialCommentRead]:
    """Lista os comentários de uma publicação visível em ordem cronológica."""
    return await social_manager.list_comments(session, current_user, post_id)


@social_router.post(
    "/posts/{post_id}/comments",
    response_model=SocialCommentRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_social_comment(
    post_id: uuid.UUID,
    data: SocialCommentCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> SocialCommentRead:
    """Cria um comentário ou resposta em thread (``parent_id`` opcional)."""
    return await social_manager.create_comment(
        session,
        current_user,
        post_id,
        content=data.content,
        parent_id=data.parent_id,
    )


@social_router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_comment(
    comment_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Exclui um comentário e suas respostas (autor ou Moderador)."""
    await social_manager.delete_comment(session, current_user, comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
