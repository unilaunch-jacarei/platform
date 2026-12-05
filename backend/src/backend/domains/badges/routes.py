import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.domains.badges.manager import badge_manager
from backend.domains.badges.permissions import (
    ensure_can_award,
    ensure_can_create,
    ensure_can_manage,
)
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCertificateRead,
    BadgeCreate,
    BadgeOverviewRead,
    BadgePublicKeyRead,
    BadgeRead,
    BadgeUpdate,
    UserBadgeRead,
)
from backend.domains.badges.signing import BadgeSigner
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.error import NotFoundError

badges_router = APIRouter(prefix="/badges", tags=["badges"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]


def get_badge_signer(settings: Annotated[Settings, Depends(get_settings)]) -> BadgeSigner:
    return BadgeSigner(settings.badge_signing_key)


Signer = Annotated[BadgeSigner, Depends(get_badge_signer)]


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


@badges_router.get("/me/progresso", response_model=BadgeOverviewRead)
async def my_badge_progress(
    current_user: CurrentUser, session: DatabaseSession
) -> BadgeOverviewRead:
    """Lista as conquistas acessíveis e o progresso do usuário."""
    return await badge_manager.overview(session, current_user)


@badges_router.post("/me/progresso", response_model=BadgeOverviewRead)
async def evaluate_my_badges(
    current_user: CurrentUser, session: DatabaseSession, signer: Signer
) -> BadgeOverviewRead:
    """Emite certificados dos critérios cumpridos e devolve o progresso atualizado."""
    return await badge_manager.overview(session, current_user, signer)


@badges_router.get("/public-key", response_model=BadgePublicKeyRead)
async def get_public_key(
    _user: CurrentUser,
    signer: Signer,
) -> BadgePublicKeyRead:
    """Expõe a chave pública para verificação independente dos certificados."""
    return BadgePublicKeyRead(
        algorithm=signer.algorithm,
        key_id=signer.key_id,
        public_key=signer.public_key,
    )


@badges_router.get(
    "/concessoes/{award_id}/certificado",
    response_model=BadgeCertificateRead,
)
async def get_badge_certificate(
    award_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    signer: Signer,
) -> BadgeCertificateRead:
    """Retorna o certificado assinado e o resultado da verificação."""
    return await badge_manager.certificate(session, award_id, current_user, signer)


@badges_router.get("/usuarios/{user_id}", response_model=list[UserBadgeRead])
async def list_user_badges(
    user_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[UserBadgeRead]:
    """Lista as conquistas de um usuário; restrito a ele mesmo ou ao moderador."""
    if current_user.id != user_id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não pode consultar as conquistas de outro usuário",
        )
    return await badge_manager.list_user_badges(session, user_id)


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
    current_user: CurrentUser,
    session: DatabaseSession,
) -> BadgeRead:
    """Cadastra uma conquista global (moderador) ou de projeto (owner/admin)."""
    await ensure_can_create(session, current_user, data.board_id)
    badge = await badge_manager.create(session, data, created_by_id=current_user.id)
    return BadgeRead.model_validate(badge)


@badges_router.patch("/{badge_id}", response_model=BadgeRead)
async def update_badge(
    badge_id: uuid.UUID,
    data: BadgeUpdate,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> BadgeRead:
    """Atualiza uma conquista; moderador (global) ou owner/admin (projeto)."""
    badge = await badge_manager.get(session, badge_id)
    await ensure_can_manage(session, badge, current_user)
    updated = await badge_manager.update(session, badge_id, data)
    return BadgeRead.model_validate(updated)


@badges_router.delete("/{badge_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_badge(
    badge_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> Response:
    """Remove uma conquista e as concessões vinculadas."""
    badge = await badge_manager.get(session, badge_id)
    await ensure_can_manage(session, badge, current_user)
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
    current_user: CurrentUser,
    session: DatabaseSession,
    signer: Signer,
) -> UserBadgeRead:
    """Concede a conquista e assina o certificado do usuário."""
    badge = await badge_manager.get(session, badge_id)
    target = await session.get(User, data.user_id)
    if target is None:
        raise NotFoundError("Usuário não encontrado")
    await ensure_can_award(session, badge, current_user, target)
    return await badge_manager.award(session, badge_id, data, current_user, signer)


@badges_router.get("/{badge_id}/concedidas", response_model=list[UserBadgeRead])
async def list_badge_awards(
    badge_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[UserBadgeRead]:
    """Lista quem conquistou a badge, com moderador, justificativa e assinatura."""
    badge = await badge_manager.get(session, badge_id)
    await ensure_can_manage(session, badge, current_user)
    return await badge_manager.list_badge_awards(session, badge_id)
