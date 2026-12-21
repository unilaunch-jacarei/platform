import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.creditos.manager import creditos_manager
from backend.domains.creditos.models import CreditLedgerEntry
from backend.domains.usuarios.models import User
from backend.error import BadRequestError, ConflictError
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def api_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
    )
    engine = create_async_engine(settings.async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    app = create_app()

    async def override_get_db():
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register(client: AsyncClient, email: str, *, superuser: bool = False) -> tuple[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0].title()},
    )
    assert response.status_code == 201, response.text
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        if superuser:
            user.is_superuser = True
            await session.commit()
        user_id = str(user.id)
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"], user_id


class TestCreditosELedger:
    async def test_saldo_inicial_zero_e_extrato_vazio(self, api_client):
        token, _ = await register(api_client, "dev@example.com")

        saldo_res = await api_client.get("/api/v1/creditos/saldo", headers=auth(token))
        assert saldo_res.status_code == 200
        assert saldo_res.json() == {"saldo": 0}

        extrato_res = await api_client.get("/api/v1/creditos/extrato", headers=auth(token))
        assert extrato_res.status_code == 200
        assert extrato_res.json() == {"saldo": 0, "items": []}

    async def test_concessao_de_badge_credita_ledger_com_default_da_raridade(self, api_client):
        mod_token, _ = await register(api_client, "mod@example.com", superuser=True)
        dev_token, dev_id = await register(api_client, "dev@example.com")

        badge_res = await api_client.post(
            "/api/v1/badges",
            json={
                "name": "Pioneiro",
                "grant_type": "merit",
                "raridade": "epica",
            },
            headers=auth(mod_token),
        )
        assert badge_res.status_code == 201, badge_res.text
        badge = badge_res.json()
        assert badge["raridade"] == "epica"
        assert badge["credit_reward"] == 350

        award_res = await api_client.post(
            f"/api/v1/badges/{badge['id']}/conceder",
            json={"user_id": dev_id, "justification": "Primeira entrega relevante"},
            headers=auth(mod_token),
        )
        assert award_res.status_code == 201, award_res.text
        award = award_res.json()

        saldo_res = await api_client.get("/api/v1/creditos/saldo", headers=auth(dev_token))
        assert saldo_res.status_code == 200
        assert saldo_res.json()["saldo"] == 350

        extrato_res = await api_client.get("/api/v1/creditos/extrato", headers=auth(dev_token))
        assert extrato_res.status_code == 200
        body = extrato_res.json()
        assert body["saldo"] == 350
        assert len(body["items"]) == 1
        assert body["items"][0]["delta"] == 350
        assert body["items"][0]["source_type"] == "badge_award"
        assert body["items"][0]["source_id"] == award["id"]

    async def test_credit_for_badge_eh_idempotente(self, api_client):
        _, dev_id = await register(api_client, "dev@example.com")
        user_uuid = uuid.UUID(dev_id)
        fake_ub_id = uuid.uuid4()

        async with api_client.session_factory() as session:
            first = await creditos_manager.credit_for_badge(
                session,
                user_id=user_uuid,
                user_badge_id=fake_ub_id,
                badge_name="Maratonista",
                amount=150,
            )
            second = await creditos_manager.credit_for_badge(
                session,
                user_id=user_uuid,
                user_badge_id=fake_ub_id,
                badge_name="Maratonista",
                amount=150,
            )
            count = await session.scalar(select(func.count(CreditLedgerEntry.id)))
            balance = await creditos_manager.get_balance(session, user_uuid)

        assert first is not None and second is not None
        assert first.id == second.id
        assert count == 1
        assert balance == 150

    async def test_debit_atomic_valida_saldo_e_idempotencia(self, api_client):
        _, dev_id = await register(api_client, "dev@example.com")
        user_uuid = uuid.UUID(dev_id)

        async with api_client.session_factory() as session:
            await creditos_manager.credit_for_badge(
                session,
                user_id=user_uuid,
                user_badge_id=uuid.uuid4(),
                badge_name="Inicial",
                amount=100,
            )
            with pytest.raises(BadRequestError):
                await creditos_manager.debit_atomic(
                    session,
                    user_id=user_uuid,
                    amount=0,
                    source_type="loja_compra",
                    source_id="zero",
                    description="Invalido",
                )
            with pytest.raises(ConflictError):
                await creditos_manager.debit_atomic(
                    session,
                    user_id=user_uuid,
                    amount=150,
                    source_type="loja_compra",
                    source_id="caro",
                    description="Item caro",
                )

            d1 = await creditos_manager.debit_atomic(
                session,
                user_id=user_uuid,
                amount=60,
                source_type="loja_compra",
                source_id="item-1",
                description="Moldura Aurora",
            )
            d2 = await creditos_manager.debit_atomic(
                session,
                user_id=user_uuid,
                amount=60,
                source_type="loja_compra",
                source_id="item-1",
                description="Moldura Aurora",
            )
            balance = await creditos_manager.get_balance(session, user_uuid)

        assert d1.id == d2.id
        assert d1.delta == -60
        assert balance == 40


class TestPinEComunidade:
    async def test_pin_maximo_tres_badges_por_usuario(self, api_client):
        mod_token, _ = await register(api_client, "mod@example.com", superuser=True)
        dev_token, dev_id = await register(api_client, "dev@example.com")

        award_ids = []
        for idx, raridade in enumerate(["comum", "rara", "epica", "lendaria"], start=1):
            b_res = await api_client.post(
                "/api/v1/badges",
                json={
                    "name": f"Conquista {idx}",
                    "grant_type": "merit",
                    "raridade": raridade,
                },
                headers=auth(mod_token),
            )
            assert b_res.status_code == 201, b_res.text
            a_res = await api_client.post(
                f"/api/v1/badges/{b_res.json()['id']}/conceder",
                json={"user_id": dev_id, "justification": f"Motivo {idx}"},
                headers=auth(mod_token),
            )
            assert a_res.status_code == 201, a_res.text
            award_ids.append(a_res.json()["id"])

        for award_id in award_ids[:3]:
            res = await api_client.patch(
                f"/api/v1/badges/me/{award_id}/pin",
                json={"is_pinned": True},
                headers=auth(dev_token),
            )
            assert res.status_code == 200, res.text
            assert res.json()["is_pinned"] is True

        # 4ª tentativa deve falhar com 400
        fourth = await api_client.patch(
            f"/api/v1/badges/me/{award_ids[3]}/pin",
            json={"is_pinned": True},
            headers=auth(dev_token),
        )
        assert fourth.status_code == 400
        assert "3" in fourth.json().get("detail", fourth.text)

        # Desfixar uma libera vaga para fixar a 4ª
        unpin = await api_client.patch(
            f"/api/v1/badges/me/{award_ids[0]}/pin",
            json={"is_pinned": False},
            headers=auth(dev_token),
        )
        assert unpin.status_code == 200
        assert unpin.json()["is_pinned"] is False

        pin_fourth = await api_client.patch(
            f"/api/v1/badges/me/{award_ids[3]}/pin",
            json={"is_pinned": True},
            headers=auth(dev_token),
        )
        assert pin_fourth.status_code == 200
        assert pin_fourth.json()["is_pinned"] is True

    async def test_comunidade_nao_expoe_email(self, api_client):
        mod_token, _ = await register(api_client, "mod@example.com", superuser=True)
        _, ana_id = await register(api_client, "ana.secreta@unilaunch.org")
        bia_token, _ = await register(api_client, "bia@unilaunch.org")

        badge_res = await api_client.post(
            "/api/v1/badges",
            json={
                "name": "Guardiã",
                "grant_type": "merit",
                "raridade": "lendaria",
                "credit_reward": 750,
            },
            headers=auth(mod_token),
        )
        assert badge_res.status_code == 201
        await api_client.post(
            f"/api/v1/badges/{badge_res.json()['id']}/conceder",
            json={"user_id": ana_id, "justification": "Excelência técnica"},
            headers=auth(mod_token),
        )

        res = await api_client.get("/api/v1/badges/comunidade", headers=auth(bia_token))
        assert res.status_code == 200, res.text
        items = res.json()
        assert len(items) == 1
        item = items[0]
        assert item["badge"]["name"] == "Guardiã"
        assert item["badge"]["raridade"] == "lendaria"
        assert item["badge"]["credit_reward"] == 750
        assert item["user"]["id"] == ana_id
        assert "email" not in item["user"]
        assert "ana.secreta@unilaunch.org" not in res.text
