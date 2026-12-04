import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import DEV_BADGE_SIGNING_KEY
from backend.database import Base
from backend.domains.badges.manager import BadgeManager
from backend.domains.badges.models import UserBadge
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCreate,
    BadgeUpdate,
)
from backend.domains.badges.signing import BadgeSigner
from backend.domains.usuarios.models import User
from backend.error import (
    BadRequestError,
    ConflictError,
    NotFoundError,
    UnprocessableEntityError,
)

AUTOMATIC = BadgeCreate(
    name="Maratonista",
    description="100 horas trabalhadas",
    icon="⏱️",
    grant_type="automatic",
    criteria_type="hours_worked",
    criteria_value=100,
)

MERIT = BadgeCreate(
    name="Mentor do Semestre",
    description="Ajudou a turma além do esperado",
    grant_type="merit",
)

SIGNER = BadgeSigner(DEV_BADGE_SIGNING_KEY)


@pytest_asyncio.fixture
async def badge_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


async def _make_user(session: AsyncSession, email: str, *, superuser: bool = False) -> User:
    user = User(
        email=email,
        hashed_password="hashed_dummy_password",
        nome=email.split("@")[0],
        is_active=True,
        is_superuser=superuser,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


@pytest_asyncio.fixture
async def moderator(badge_session: AsyncSession) -> User:
    return await _make_user(badge_session, "moderator@example.com", superuser=True)


@pytest_asyncio.fixture
async def member(badge_session: AsyncSession) -> User:
    return await _make_user(badge_session, "member@example.com")


class TestCatalog:
    async def test_cria_e_recupera_conquista_automatica(self, badge_session):
        manager = BadgeManager()

        badge = await manager.create(badge_session, AUTOMATIC)
        loaded = await manager.get(badge_session, badge.id)

        assert loaded.id == badge.id
        assert loaded.name == "Maratonista"
        assert loaded.criteria_type == "hours_worked"
        assert loaded.criteria_value == 100
        assert loaded.grant_type == "automatic"

    async def test_cria_conquista_por_merito(self, badge_session):
        manager = BadgeManager()

        badge = await manager.create(badge_session, MERIT)

        assert badge.grant_type == "merit"
        assert badge.criteria_type is None
        assert badge.criteria_value is None

    async def test_nome_duplicado_levanta_conflito(self, badge_session):
        manager = BadgeManager()
        await manager.create(badge_session, AUTOMATIC)

        with pytest.raises(ConflictError):
            await manager.create(badge_session, AUTOMATIC)

    async def test_conquista_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.get(badge_session, uuid.uuid4())

    async def test_lista_ordenada_por_nome(self, badge_session):
        manager = BadgeManager()
        await manager.create(badge_session, AUTOMATIC)
        await manager.create(badge_session, MERIT)

        badges = await manager.list(badge_session)

        assert [badge.name for badge in badges] == ["Maratonista", "Mentor do Semestre"]

    async def test_atualiza_descricao_e_icone(self, badge_session):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        updated = await manager.update(
            badge_session,
            badge.id,
            BadgeUpdate(description="Nova", icon="🏅"),
        )

        assert updated.description == "Nova"
        assert updated.icon == "🏅"
        assert updated.criteria_value == 100

    async def test_atualiza_nome(self, badge_session):
        manager = BadgeManager()
        badge = await manager.create(badge_session, MERIT)

        updated = await manager.update(
            badge_session, badge.id, BadgeUpdate(name="Mentor Vitalício")
        )

        assert updated.name == "Mentor Vitalício"

    async def test_atualizacao_incoerente_levanta_erro(self, badge_session):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        with pytest.raises(UnprocessableEntityError):
            await manager.update(badge_session, badge.id, BadgeUpdate(grant_type="merit"))

    async def test_atualizacao_com_nome_duplicado_levanta_conflito(self, badge_session):
        manager = BadgeManager()
        await manager.create(badge_session, AUTOMATIC)
        second = await manager.create(badge_session, MERIT)

        with pytest.raises(ConflictError):
            await manager.update(badge_session, second.id, BadgeUpdate(name="Maratonista"))

    async def test_atualizacao_de_conquista_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.update(badge_session, uuid.uuid4(), BadgeUpdate(name="X"))

    async def test_remove_conquista(self, badge_session):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        await manager.delete(badge_session, badge.id)

        with pytest.raises(NotFoundError):
            await manager.get(badge_session, badge.id)

    async def test_remover_conquista_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.delete(badge_session, uuid.uuid4())


class TestAward:
    async def test_concede_automatica_sem_moderador(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        award = await manager.award(
            badge_session, badge.id, AwardBadgeRequest(user_id=member.id), moderator, SIGNER
        )

        assert award.user_id == member.id
        assert award.badge_id == badge.id
        assert award.awarded_by_id is None
        assert award.justification is None
        assert award.badge is not None and award.badge.name == "Maratonista"
        assert award.user is not None and award.user.email == member.email

    async def test_concede_por_merito_registra_moderador(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, MERIT)

        award = await manager.award(
            badge_session,
            badge.id,
            AwardBadgeRequest(user_id=member.id, justification="Destaque no projeto"),
            moderator,
            SIGNER,
        )

        assert award.awarded_by_id == moderator.id
        assert award.justification == "Destaque no projeto"

    async def test_merito_sem_justificativa_levanta_erro(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, MERIT)

        with pytest.raises(UnprocessableEntityError):
            await manager.award(
                badge_session, badge.id, AwardBadgeRequest(user_id=member.id), moderator, SIGNER
            )

    async def test_automatica_com_justificativa_levanta_bad_request(
        self, badge_session, moderator, member
    ):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        with pytest.raises(BadRequestError):
            await manager.award(
                badge_session,
                badge.id,
                AwardBadgeRequest(user_id=member.id, justification="manual"),
                moderator,
                SIGNER,
            )

    async def test_concessao_duplicada_levanta_conflito(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)
        request = AwardBadgeRequest(user_id=member.id)
        await manager.award(badge_session, badge.id, request, moderator, SIGNER)

        with pytest.raises(ConflictError):
            await manager.award(badge_session, badge.id, request, moderator, SIGNER)

    async def test_conceder_a_conquista_inexistente_levanta_not_found(
        self, badge_session, moderator, member
    ):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.award(
                badge_session, uuid.uuid4(), AwardBadgeRequest(user_id=member.id), moderator, SIGNER
            )

    async def test_conceder_a_usuario_inexistente_levanta_not_found(self, badge_session, moderator):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)

        with pytest.raises(NotFoundError):
            await manager.award(
                badge_session, badge.id, AwardBadgeRequest(user_id=uuid.uuid4()), moderator, SIGNER
            )

    async def test_busca_concessao(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)
        created = await manager.award(
            badge_session, badge.id, AwardBadgeRequest(user_id=member.id), moderator, SIGNER
        )

        found = await manager.get_award(badge_session, created.id)

        assert found.id == created.id
        assert found.badge is not None

    async def test_busca_concessao_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.get_award(badge_session, uuid.uuid4())


class TestQueries:
    async def test_lista_conquistas_do_usuario_em_ordem_decrescente(
        self, badge_session, moderator, member
    ):
        manager = BadgeManager()
        first = await manager.create(badge_session, AUTOMATIC)
        second = await manager.create(badge_session, MERIT)
        old = await manager.award(
            badge_session, first.id, AwardBadgeRequest(user_id=member.id), moderator, SIGNER
        )
        new = await manager.award(
            badge_session,
            second.id,
            AwardBadgeRequest(user_id=member.id, justification="Motivo"),
            moderator,
            SIGNER,
        )
        await badge_session.execute(
            update(UserBadge)
            .where(UserBadge.id == old.id)
            .values(awarded_at=datetime.now(UTC) - timedelta(days=2))
        )
        await badge_session.execute(
            update(UserBadge).where(UserBadge.id == new.id).values(awarded_at=datetime.now(UTC))
        )
        await badge_session.commit()

        awards = await manager.list_user_badges(badge_session, member.id)

        assert [award.id for award in awards] == [new.id, old.id]

    async def test_lista_conquistas_de_usuario_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.list_user_badges(badge_session, uuid.uuid4())

    async def test_lista_quem_conquistou(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, MERIT)
        await manager.award(
            badge_session,
            badge.id,
            AwardBadgeRequest(user_id=member.id, justification="Motivo"),
            moderator,
            SIGNER,
        )

        awards = await manager.list_badge_awards(badge_session, badge.id)

        assert len(awards) == 1
        assert awards[0].user is not None and awards[0].user.email == member.email
        assert awards[0].justification == "Motivo"

    async def test_lista_concedidas_de_conquista_inexistente_levanta_not_found(self, badge_session):
        manager = BadgeManager()

        with pytest.raises(NotFoundError):
            await manager.list_badge_awards(badge_session, uuid.uuid4())

    async def test_remover_conquista_remove_concessoes(self, badge_session, moderator, member):
        manager = BadgeManager()
        badge = await manager.create(badge_session, AUTOMATIC)
        await manager.award(
            badge_session, badge.id, AwardBadgeRequest(user_id=member.id), moderator, SIGNER
        )

        await manager.delete(badge_session, badge.id)

        assert await manager.list_user_badges(badge_session, member.id) == []
