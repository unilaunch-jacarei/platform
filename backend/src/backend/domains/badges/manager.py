from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.badges.models import Badge, BadgeCriteriaType, BadgeGrantType, UserBadge
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCertificateRead,
    BadgeCreate,
    BadgeOverviewRead,
    BadgeProgressRead,
    BadgeProjectRead,
    BadgeUpdate,
    UserBadgeRead,
    validate_grant_criteria,
)
from backend.domains.badges.signing import BadgeSigner, canonical_payload, payload_as_dict
from backend.domains.boards.dependencies import get_user_board_role, has_board_role
from backend.domains.boards.models import Board, BoardMember, BoardRole
from backend.domains.companion.manager import companion_manager
from backend.domains.notificacoes.service import notificar_conquista
from backend.domains.social.models import PostEventType
from backend.domains.social.service import create_activity_post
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
            tier=data.tier,
            relief_svg=data.relief_svg,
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

        award = self._signed_award(badge, target.id, signer, awarded_by_id, justification)
        session.add(award)
        try:
            await create_activity_post(
                session,
                event_type=PostEventType.BADGE,
                event_id=award.id,
                user_id=target.id,
                content=f"Conquistou a badge “{badge.name}”.",
                project_id=badge.board_id,
            )
            await notificar_conquista(
                session,
                award_id=award.id,
                recipient_id=target.id,
                actor_id=awarded_by_id,
            )
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise ConflictError(_ALREADY_AWARDED) from None

        await session.refresh(award)
        return await self.get_award(session, award.id)

    @staticmethod
    def _signed_award(
        badge: Badge,
        user_id: uuid.UUID,
        signer: BadgeSigner,
        awarded_by_id: uuid.UUID | None = None,
        justification: str | None = None,
    ) -> UserBadge:
        award = UserBadge(
            id=uuid.uuid4(),
            user_id=user_id,
            badge_id=badge.id,
            awarded_by_id=awarded_by_id,
            justification=justification,
            awarded_at=datetime.now(UTC),
            signature_algorithm=signer.algorithm,
            signature_key_id=signer.key_id,
        )
        award.signature = signer.sign(canonical_payload(award, badge))
        return award

    async def overview(
        self, session: AsyncSession, user: User, signer: BadgeSigner | None = None
    ) -> BadgeOverviewRead:
        projects = select(Board.id, Board.title, Board.owner_id, BoardMember.role).outerjoin(
            BoardMember,
            and_(BoardMember.board_id == Board.id, BoardMember.user_id == user.id),
        )
        if not user.is_superuser:
            projects = projects.where(or_(Board.owner_id == user.id, BoardMember.role.is_not(None)))
        project_rows = (await session.execute(projects.order_by(Board.title, Board.id))).all()
        scopes = [
            BadgeProjectRead(
                id=board_id,
                title=title,
                can_create=user.is_superuser
                or owner_id == user.id
                or has_board_role(role, BoardRole.ADMIN),
            )
            for board_id, title, owner_id, role in project_rows
        ]

        catalog = (
            select(Badge, Board.title, UserBadge.id, UserBadge.awarded_at)
            .outerjoin(Board, Board.id == Badge.board_id)
            .outerjoin(
                UserBadge, and_(UserBadge.badge_id == Badge.id, UserBadge.user_id == user.id)
            )
            .where(
                or_(
                    Badge.board_id.is_(None),
                    Badge.board_id.in_([scope.id for scope in scopes]),
                    UserBadge.id.is_not(None),
                )
            )
            .order_by(Badge.name, Badge.id)
        )
        rows = (await session.execute(catalog)).all()
        hours = {}
        if any(badge.criteria_type == BadgeCriteriaType.HOURS_WORKED for badge, *_ in rows):
            hours = {
                total.board_id: total.total_duration_seconds
                for total in await companion_manager.user_hours(session, user)
            }
        global_seconds = sum(hours.values())
        progress = {
            badge.id: (
                hours.get(badge.board_id, 0) if badge.board_id else global_seconds,
                badge.criteria_value * 3600,
            )
            for badge, *_ in rows
            if badge.criteria_type == BadgeCriteriaType.HOURS_WORKED and badge.criteria_value
        }

        new_award_ids = set()
        if signer is not None:
            eligible = []
            for badge, _, award_id, _ in rows:
                completed, target = progress.get(badge.id, (0, 1))
                if award_id is None and completed >= target:
                    eligible.append(self._signed_award(badge, user.id, signer))
            if eligible:
                new_award_ids = await self._insert_earned_awards(session, eligible)
                badges_by_id = {badge.id: badge for badge, *_ in rows}
                for award in eligible:
                    if award.id not in new_award_ids:
                        continue
                    badge = badges_by_id[award.badge_id]
                    await create_activity_post(
                        session,
                        event_type=PostEventType.BADGE,
                        event_id=award.id,
                        user_id=user.id,
                        content=f"Conquistou a badge “{badge.name}”.",
                        project_id=badge.board_id,
                    )
                    await notificar_conquista(
                        session,
                        award_id=award.id,
                        recipient_id=user.id,
                        actor_id=None,
                    )
                await session.commit()
                rows = (await session.execute(catalog)).all()

        achievements = []
        for badge, title, award_id, awarded_at in rows:
            completed, target = progress.get(badge.id, (None, None))
            achievements.append(
                BadgeProgressRead(
                    badge=badge,
                    board_title=title,
                    award_id=award_id,
                    awarded_at=awarded_at,
                    completed_seconds=completed,
                    target_seconds=target,
                )
            )
        return BadgeOverviewRead(
            achievements=achievements,
            projects=scopes,
            can_create_global=user.is_superuser,
            newly_earned=[item for item in achievements if item.award_id in new_award_ids],
        )

    @staticmethod
    async def _insert_earned_awards(
        session: AsyncSession, awards: list[UserBadge]
    ) -> set[uuid.UUID]:
        insert = sqlite_insert if session.get_bind().dialect.name == "sqlite" else pg_insert
        result = await session.scalars(
            insert(UserBadge)
            .values(
                [
                    {
                        "id": award.id,
                        "user_id": award.user_id,
                        "badge_id": award.badge_id,
                        "awarded_at": award.awarded_at,
                        "signature": award.signature,
                        "signature_algorithm": award.signature_algorithm,
                        "signature_key_id": award.signature_key_id,
                    }
                    for award in awards
                ]
            )
            .on_conflict_do_nothing(index_elements=[UserBadge.user_id, UserBadge.badge_id])
            .returning(UserBadge.id)
        )
        return set(result)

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
