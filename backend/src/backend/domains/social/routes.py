import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.social.manager import social_manager
from backend.domains.social.models import PostType
from backend.domains.social.schemas import (
    CommentCreate,
    CommentPage,
    CommentRead,
    PostCreate,
    PostPage,
    PostRead,
)
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.infra.limiter import get_user_or_client_address, limiter

posts_router = APIRouter(prefix="/posts", tags=["posts"])
comments_router = APIRouter(prefix="/comments", tags=["comments"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@posts_router.get("", response_model=PostPage)
async def list_posts(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
    post_type: PostType | None = None,
    project_id: uuid.UUID | None = None,
) -> PostPage:
    """Lista a timeline por cursor, da mais recente para a mais antiga."""
    return await social_manager.list(
        session,
        current_user,
        limit=limit,
        cursor=cursor,
        post_type=post_type,
        project_id=project_id,
    )


@posts_router.get("/saved", response_model=PostPage)
async def list_saved_posts(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> PostPage:
    """Lista as publicações salvas apenas pelo usuário autenticado."""
    return await social_manager.list_saved(session, current_user, limit=limit, cursor=cursor)


@posts_router.post("", response_model=PostRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute", key_func=get_user_or_client_address)
async def create_post(
    request: Request,
    data: PostCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Publica um texto em nome do usuário autenticado."""
    return await social_manager.create(session, current_user, data)


@posts_router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def delete_post(
    request: Request,
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Exclui uma publicação manual do próprio usuário autenticado."""
    await social_manager.delete(session, current_user, post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@posts_router.post("/{post_id}/like", response_model=PostRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def like_post(
    request: Request,
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Curte uma publicação; repetir a ação não cria registros duplicados."""
    return await social_manager.like(session, current_user, post_id)


@posts_router.delete("/{post_id}/like", response_model=PostRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def unlike_post(
    request: Request,
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Desfaz a curtida do usuário autenticado."""
    return await social_manager.unlike(session, current_user, post_id)


@posts_router.post("/{post_id}/bookmark", response_model=PostRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def save_post(
    request: Request,
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Salva uma publicação; repetir a ação não cria registros duplicados."""
    return await social_manager.save(session, current_user, post_id)


@posts_router.delete("/{post_id}/bookmark", response_model=PostRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def unsave_post(
    request: Request,
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Desfaz o salvamento do usuário autenticado."""
    return await social_manager.unsave(session, current_user, post_id)


@posts_router.get("/{post_id}/comments", response_model=CommentPage)
async def list_comments(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> CommentPage:
    """Lista comentários de topo da publicação, com as respostas aninhadas."""
    return await social_manager.list_comments(
        session, current_user, post_id, limit=limit, cursor=cursor
    )


@posts_router.post(
    "/{post_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def create_comment(
    request: Request,
    post_id: uuid.UUID,
    data: CommentCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CommentRead:
    """Comenta em uma publicação existente."""
    return await social_manager.create_comment(session, current_user, post_id, data)


@posts_router.post(
    "/{post_id}/comments/{comment_id}/reply",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def reply_comment(
    request: Request,
    post_id: uuid.UUID,
    comment_id: uuid.UUID,
    data: CommentCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CommentRead:
    """Responde um comentário de topo da mesma publicação."""
    return await social_manager.create_reply(session, current_user, post_id, comment_id, data)


@comments_router.post("/{comment_id}/like", response_model=CommentRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def like_comment(
    request: Request,
    comment_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CommentRead:
    """Curte um comentário; repetir a ação não cria registros duplicados."""
    return await social_manager.like_comment(session, current_user, comment_id)


@comments_router.delete("/{comment_id}/like", response_model=CommentRead)
@limiter.limit("30/minute", key_func=get_user_or_client_address)
async def unlike_comment(
    request: Request,
    comment_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> CommentRead:
    """Desfaz a curtida do comentário."""
    return await social_manager.unlike_comment(session, current_user, comment_id)
