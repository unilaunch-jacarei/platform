from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.badges.models import Badge, BadgeGrantType, UserBadge
from backend.domains.badges.schemas import (
    MAX_PINNED_BADGES,
    AwardBadgeRequest,
    BadgeCreate,
    BadgeRead,
    BadgeUpdate,
    ComunidadeBadgeAwardRead,
    ComunidadeUserRead,
    UserBadgeRead,
    validate_grant_criteria,
)
from backend.domains.creditos.models import DEFAULT_CREDIT_REWARD_BY_RARIDADE
from backend.domains.usuarios.models import User
from backend.error import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    UnprocessableEntityError,
)

_DUPLICATE_NAME = "Já existe uma conquista com esse nome"
_ALREADY_AWARDED = "O usuário já possui esta conquista"


class BadgeManager:
    """Catálogo de conquistas e concessões aos usuários."""

    async def list(self, session: AsyncSession) -> list[Badge]:
        return list(await session.scalars(select(Badge).order_by(Badge.name)))

    async def get(self, session: AsyncSession, badge_id: uuid.UUID) -> Badge:
        badge = await session.scalar(select(Badge).where(Badge.id == badge_id))
        if badge is None:
            raise NotFoundError("Conquista não encontrada")
        return badge

    async def create(self, session: AsyncSession, data: BadgeCreate) -> Badge:
        credit_reward = (
            data.credit_reward
            if data.credit_reward is not None
            else DEFAULT_CREDIT_REWARD_BY_RARIDADE[data.raridade.value]
        )
        badge = Badge(
            name=data.name,
            description=data.description,
            icon=data.icon,
            image_url=data.image_url,
            grant_type=data.grant_type,
            criteria_type=data.criteria_type,
            criteria_value=data.criteria_value,
            raridade=data.raridade,
            credit_reward=credit_reward,
        )
        session.add(badge)
        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError(_DUPLICATE_NAME) from None

        await session.refresh(badge)
        return badge

    async def update(self, session: AsyncSession, badge_id: uuid.UUID, data: BadgeUpdate) -> Badge:
        badge = await self.get(session, badge_id)
        changes = data.model_dump(exclude_unset=True)

        grant_type = BadgeGrantType(changes.get("grant_type", badge.grant_type))
        criteria_type = changes.get("criteria_type", badge.criteria_type)
        criteria_value = changes.get("criteria_value", badge.criteria_value)
        try:
            validate_grant_criteria(grant_type, criteria_type, criteria_value)
        except ValueError as exc:
            raise UnprocessableEntityError(str(exc)) from exc

        for field, value in changes.items():
            setattr(badge, field, value)

        try:
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError(_DUPLICATE_NAME) from None

        await session.refresh(badge)
        return badge

    async def delete(self, session: AsyncSession, badge_id: uuid.UUID) -> None:
        badge = await self.get(session, badge_id)
        await session.execute(delete(UserBadge).where(UserBadge.badge_id == badge.id))
        await session.delete(badge)
        await session.commit()

    async def award(
        self,
        session: AsyncSession,
        badge_id: uuid.UUID,
        data: AwardBadgeRequest,
        moderator: User,
    ) -> UserBadgeRead:
        badge = await self.get(session, badge_id)
        target = await session.get(User, data.user_id)
        if target is None:
            raise NotFoundError("Usuário não encontrado")

        existing = await session.scalar(
            select(UserBadge.id).where(
                UserBadge.user_id == data.user_id,
                UserBadge.badge_id == badge_id,
            )
        )
        if existing is not None:
            raise ConflictError(_ALREADY_AWARDED)

        justification = data.justification
        awarded_by_id: uuid.UUID | None = None
        if badge.grant_type == BadgeGrantType.MERIT:
            if not justification:
                raise UnprocessableEntityError(
                    "Concessões por mérito exigem justificativa do moderador"
                )
            awarded_by_id = moderator.id
        else:
            if justification:
                raise BadRequestError("Conquistas automáticas não aceitam justificativa")
            justification = None

        award = UserBadge(
            user_id=target.id,
            badge_id=badge.id,
            awarded_by_id=awarded_by_id,
            justification=justification,
        )
        session.add(award)
        try:
            await session.flush()
            # Import lazy para evitar ciclo entre domínios.
            from backend.domains.creditos.manager import creditos_manager

            await creditos_manager.credit_for_badge(
                session,
                user_id=target.id,
                user_badge_id=award.id,
                badge_name=badge.name,
                amount=badge.credit_reward,
                commit=False,
            )
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError(_ALREADY_AWARDED) from None

        await session.refresh(award)
        return await self.get_award(session, award.id)

    async def set_pinned(
        self,
        session: AsyncSession,
        user_id: uuid.UUID,
        user_badge_id: uuid.UUID,
        is_pinned: bool,
    ) -> UserBadgeRead:
        award = await session.scalar(
            select(UserBadge).where(
                UserBadge.id == user_badge_id,
                UserBadge.user_id == user_id,
            )
        )
        if award is None:
            raise NotFoundError("Concessão não encontrada")

        if is_pinned and not award.is_pinned:
            pinned_count = await session.scalar(
                select(func.count(UserBadge.id)).where(
                    UserBadge.user_id == user_id,
                    UserBadge.is_pinned.is_(True),
                )
            )
            if int(pinned_count or 0) >= MAX_PINNED_BADGES:
                raise BadRequestError(
                    f"Você pode fixar no máximo {MAX_PINNED_BADGES} Badges em destaque."
                )

        award.is_pinned = is_pinned
        await session.commit()
        return await self.get_award(session, award.id)

    async def list_comunidade_awards(
        self, session: AsyncSession, limit: int = 30
    ) -> list[ComunidadeBadgeAwardRead]:
        awards = list(
            await session.scalars(
                select(UserBadge)
                .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
                .order_by(UserBadge.awarded_at.desc(), UserBadge.id.desc())
                .limit(limit)
            )
        )
        return [
            ComunidadeBadgeAwardRead(
                id=award.id,
                badge=BadgeRead.model_validate(award.badge),
                user=ComunidadeUserRead(
                    id=award.user.id,
                    nome=award.user.nome or "Participante",
                    papel_conta=award.user.papel_conta,
                ),
                awarded_at=award.awarded_at,
                is_pinned=award.is_pinned,
            )
            for award in awards
        ]

    async def get_award(self, session: AsyncSession, award_id: uuid.UUID) -> UserBadgeRead:
        award = await session.scalar(
            select(UserBadge)
            .where(UserBadge.id == award_id)
            .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
        )
        if award is None:
            raise NotFoundError("Concessão não encontrada")
        return UserBadgeRead.model_validate(award)

    async def list_user_badges(
        self, session: AsyncSession, user_id: uuid.UUID
    ) -> list[UserBadgeRead]:
        user = await session.get(User, user_id)
        if user is None:
            raise NotFoundError("Usuário não encontrado")

        awards = list(
            await session.scalars(
                select(UserBadge)
                .where(UserBadge.user_id == user_id)
                .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
                .order_by(UserBadge.awarded_at.desc())
            )
        )
        return [UserBadgeRead.model_validate(award) for award in awards]

    async def list_badge_awards(
        self, session: AsyncSession, badge_id: uuid.UUID
    ) -> list[UserBadgeRead]:
        await self.get(session, badge_id)

        awards = list(
            await session.scalars(
                select(UserBadge)
                .where(UserBadge.badge_id == badge_id)
                .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
                .order_by(UserBadge.awarded_at.desc())
            )
        )
        return [UserBadgeRead.model_validate(award) for award in awards]


badge_manager = BadgeManager()
