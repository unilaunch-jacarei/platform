import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.badges.manager import badge_manager
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCreate,
    BadgeRead,
    BadgeUpdate,
    ComunidadeBadgeAwardRead,
    PinBadgeRequest,
    UserBadgeRead,
)
from backend.domains.usuarios.auth import current_active_user, current_superuser
from backend.domains.usuarios.models import User

badges_router = APIRouter(prefix="/badges", tags=["badges"])

CurrentUser = Annotated[User, Depends(current_active_user)]
CurrentModerator = Annotated[User, Depends(current_superuser)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


@badges_router.get("", response_model=list[BadgeRead])
async def list_badges(
    _user: CurrentUser,
    session: DatabaseSession,
) -> list[BadgeRead]:
    """Lista o catálogo de conquistas disponíveis."""
    badges = await badge_manager.list(session)
    return [BadgeRead.model_validate(badge) for badge in badges]


@badges_router.get("/me", response_model=list[UserBadgeRead])
async def list_my_badges(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[UserBadgeRead]:
    """Lista as conquistas do usuário autenticado."""
    return await badge_manager.list_user_badges(session, current_user.id)


@badges_router.patch("/me/{user_badge_id}/pin", response_model=UserBadgeRead)
async def pin_my_badge(
    user_badge_id: uuid.UUID,
    data: PinBadgeRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> UserBadgeRead:
    """Fixa ou desfixa uma Badge do usuário autenticado (máximo 3 fixadas)."""
    return await badge_manager.set_pinned(session, current_user.id, user_badge_id, data.is_pinned)


@badges_router.get("/comunidade", response_model=list[ComunidadeBadgeAwardRead])
async def list_comunidade_badges(
    _user: CurrentUser,
    session: DatabaseSession,
    limit: int = Query(default=30, ge=1, le=100),
) -> list[ComunidadeBadgeAwardRead]:
    """Lista conquistas recentes da comunidade sem expor e-mail de terceiros."""
    return await badge_manager.list_comunidade_awards(session, limit=limit)


@badges_router.get("/usuarios/{user_id}", response_model=list[UserBadgeRead])
async def list_user_badges(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[UserBadgeRead]:
    """Lista as conquistas de um usuário para qualquer participante autenticado."""
    badges = await badge_manager.list_user_badges(session, user_id)
    if current_user.id != user_id and not current_user.is_superuser:
        # Remove dados de identificação privada (como e-mail) ao exibir para terceiros.
        return [item.model_copy(update={"user": None}) for item in badges]
    return badges


@badges_router.get("/{badge_id}", response_model=BadgeRead)
async def get_badge(
    badge_id: uuid.UUID,
    _user: CurrentUser,
    session: DatabaseSession,
) -> BadgeRead:
    """Retorna uma conquista do catálogo."""
    badge = await badge_manager.get(session, badge_id)
    return BadgeRead.model_validate(badge)


@badges_router.post("", response_model=BadgeRead, status_code=status.HTTP_201_CREATED)
async def create_badge(
    data: BadgeCreate,
    _moderator: CurrentModerator,
    session: DatabaseSession,
) -> BadgeRead:
    """Cadastra uma conquista; restrito ao moderador."""
    badge = await badge_manager.create(session, data)
    return BadgeRead.model_validate(badge)


@badges_router.patch("/{badge_id}", response_model=BadgeRead)
async def update_badge(
    badge_id: uuid.UUID,
    data: BadgeUpdate,
    _moderator: CurrentModerator,
    session: DatabaseSession,
) -> BadgeRead:
    """Atualiza uma conquista do catálogo; restrito ao moderador."""
    badge = await badge_manager.update(session, badge_id, data)
    return BadgeRead.model_validate(badge)


@badges_router.delete("/{badge_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_badge(
    badge_id: uuid.UUID,
    _moderator: CurrentModerator,
    session: DatabaseSession,
) -> Response:
    """Remove uma conquista e as concessões vinculadas; restrito ao moderador."""
    await badge_manager.delete(session, badge_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@badges_router.post(
    "/{badge_id}/conceder",
    response_model=UserBadgeRead,
    status_code=status.HTTP_201_CREATED,
)
async def award_badge(
    badge_id: uuid.UUID,
    data: AwardBadgeRequest,
    moderator: CurrentModerator,
    session: DatabaseSession,
) -> UserBadgeRead:
    """Concede a conquista a um usuário; restrito ao moderador."""
    return await badge_manager.award(session, badge_id, data, moderator)


@badges_router.get("/{badge_id}/concedidas", response_model=list[UserBadgeRead])
async def list_badge_awards(
    badge_id: uuid.UUID,
    _moderator: CurrentModerator,
    session: DatabaseSession,
) -> list[UserBadgeRead]:
    """Lista quem conquistou a badge, com moderador e justificativa."""
    return await badge_manager.list_badge_awards(session, badge_id)
