import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.social.manager import social_manager
from backend.domains.social.models import PostType
from backend.domains.social.schemas import PostCreate, PostRead
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

posts_router = APIRouter(prefix="/posts", tags=["posts"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@posts_router.get("", response_model=list[PostRead])
async def list_posts(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    post_type: PostType | None = None,
    project_id: uuid.UUID | None = None,
) -> list[PostRead]:
    """Lista as publicações do feed, da mais recente para a mais antiga."""
    return await social_manager.list(
        session,
        current_user,
        limit=limit,
        offset=offset,
        post_type=post_type,
        project_id=project_id,
    )


@posts_router.post("", response_model=PostRead, status_code=status.HTTP_201_CREATED)
async def create_post(
    data: PostCreate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> PostRead:
    """Publica um texto em nome do usuário autenticado."""
    return await social_manager.create(session, current_user, data)


@posts_router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    post_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Exclui uma publicação manual do próprio usuário autenticado."""
    await social_manager.delete(session, current_user, post_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
