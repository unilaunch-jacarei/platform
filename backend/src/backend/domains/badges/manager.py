from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.badges.models import Badge, BadgeGrantType, UserBadge
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCertificateRead,
    BadgeCreate,
    BadgeUpdate,
    UserBadgeRead,
    validate_grant_criteria,
)
from backend.domains.badges.signing import BadgeSigner, canonical_payload, payload_as_dict
from backend.domains.boards.dependencies import get_user_board_role, has_board_role
from backend.domains.boards.models import BoardRole
from backend.domains.usuarios.models import User
from backend.error import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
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

    async def create(
        self,
        session: AsyncSession,
        data: BadgeCreate,
        created_by_id: uuid.UUID | None = None,
    ) -> Badge:
        badge = Badge(
            board_id=data.board_id,
            created_by_id=created_by_id,
            name=data.name,
            description=data.description,
            icon=data.icon,
            image_url=data.image_url,
            grant_type=data.grant_type,
            criteria_type=data.criteria_type,
            criteria_value=data.criteria_value,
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
        signer: BadgeSigner,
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
            awarded_at=datetime.now(UTC),
        )
        session.add(award)
        try:
            await session.flush()
            payload = canonical_payload(award, badge)
            award.signature = signer.sign(payload)
            award.signature_algorithm = signer.algorithm
            award.signature_key_id = signer.key_id
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError(_ALREADY_AWARDED) from None

        await session.refresh(award)
        return await self.get_award(session, award.id)

    async def get_award(self, session: AsyncSession, award_id: uuid.UUID) -> UserBadgeRead:
        award = await session.scalar(
            select(UserBadge)
            .where(UserBadge.id == award_id)
            .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
        )
        if award is None:
            raise NotFoundError("Concessão não encontrada")
        return UserBadgeRead.model_validate(award)

    async def certificate(
        self,
        session: AsyncSession,
        award_id: uuid.UUID,
        viewer: User,
        signer: BadgeSigner,
    ) -> BadgeCertificateRead:
        award = await session.scalar(
            select(UserBadge)
            .where(UserBadge.id == award_id)
            .options(selectinload(UserBadge.badge), selectinload(UserBadge.user))
        )
        if award is None:
            raise NotFoundError("Concessão não encontrada")

        badge = award.badge
        allowed = viewer.id == award.user_id or viewer.is_superuser
        if not allowed and badge.board_id is not None:
            role = await get_user_board_role(session, badge.board_id, viewer)
            allowed = has_board_role(role, BoardRole.ADMIN)
        if not allowed:
            raise ForbiddenError("Você não pode consultar este certificado")

        payload = canonical_payload(award, badge)
        return BadgeCertificateRead(
            award_id=award.id,
            badge_id=badge.id,
            badge_name=badge.name,
            board_id=badge.board_id,
            user_id=award.user_id,
            awarded_at=award.awarded_at,
            awarded_by_id=award.awarded_by_id,
            justification=award.justification,
            grant_type=badge.grant_type,
            signature=award.signature,
            signature_algorithm=award.signature_algorithm,
            signature_key_id=award.signature_key_id,
            public_key=signer.public_key,
            payload=payload_as_dict(award, badge),
            valid=signer.verify(payload, award.signature),
        )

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
