import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.creditos.manager import creditos_manager
from backend.domains.creditos.models import CreditLedgerEntry
from backend.domains.loja.models import SEED_COSMETICOS, Cosmetico, UsuarioCosmetico
from backend.domains.usuarios.models import User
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


async def register(client: AsyncClient, email: str) -> tuple[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0].title()},
    )
    assert response.status_code == 201, response.text
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user_id = str(user.id)
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"], user_id


async def seed_cosmeticos(client: AsyncClient) -> dict[str, str]:
    slugs: dict[str, str] = {}
    async with client.session_factory() as session:
        for item in SEED_COSMETICOS:
            cosmetico = Cosmetico(
                slug=str(item["slug"]),
                nome=str(item["nome"]),
                descricao=str(item["descricao"]),
                categoria=str(item["categoria"]),
                raridade=str(item["raridade"]),
                preco_creditos=int(item["preco_creditos"]),
                token_key=str(item["token_key"]),
            )
            session.add(cosmetico)
            await session.flush()
            slugs[cosmetico.slug] = str(cosmetico.id)
        await session.commit()
    return slugs


async def creditar(client: AsyncClient, user_id: str, amount: int, source: str = "inicial") -> None:
    async with client.session_factory() as session:
        await creditos_manager.credit_for_badge(
            session,
            user_id=uuid.UUID(user_id),
            user_badge_id=uuid.uuid4(),
            badge_name=source,
            amount=amount,
        )


class TestLojaCatalogo:
    async def test_catalogo_exige_autenticacao(self, api_client):
        res = await api_client.get("/api/v1/loja/cosmeticos")
        assert res.status_code == 401

    async def test_catalogo_lista_16_itens_com_saldo_e_filtro_por_categoria(self, api_client):
        token, _ = await register(api_client, "dev@example.com")
        await seed_cosmeticos(api_client)

        res = await api_client.get("/api/v1/loja/cosmeticos", headers=auth(token))
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["saldo"] == 0
        assert len(body["items"]) == 16
        assert all(item["owned"] is False for item in body["items"])
        assert all(item["equipped"] is False for item in body["items"])

        counts: dict[str, int] = {}
        for item in body["items"]:
            counts[item["categoria"]] = counts.get(item["categoria"], 0) + 1
            assert 50 <= item["preco_creditos"] <= 900
        assert counts == {"moldura": 4, "capa": 4, "efeito": 4, "titulo": 4}

        filtered = await api_client.get(
            "/api/v1/loja/cosmeticos?categoria=titulo", headers=auth(token)
        )
        assert filtered.status_code == 200, filtered.text
        assert len(filtered.json()["items"]) == 4
        assert {item["categoria"] for item in filtered.json()["items"]} == {"titulo"}

        invalid = await api_client.get(
            "/api/v1/loja/cosmeticos?categoria=avatar", headers=auth(token)
        )
        assert invalid.status_code == 422


class TestLojaCompra:
    async def test_compra_debita_uma_vez_e_eh_idempotente(self, api_client):
        token, user_id = await register(api_client, "dev@example.com")
        slugs = await seed_cosmeticos(api_client)
        await creditar(api_client, user_id, 200)
        cosmetico_id = slugs["neon-violeta"]

        res = await api_client.post(
            f"/api/v1/loja/cosmeticos/{cosmetico_id}/comprar", headers=auth(token)
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["already_owned"] is False
        assert body["saldo"] == 150
        assert body["item"]["owned"] is True
        assert body["item"]["equipped"] is False

        again = await api_client.post(
            f"/api/v1/loja/cosmeticos/{cosmetico_id}/comprar", headers=auth(token)
        )
        assert again.status_code == 200, again.text
        again_body = again.json()
        assert again_body["already_owned"] is True
        assert again_body["saldo"] == 150

        catalog = await api_client.get("/api/v1/loja/cosmeticos", headers=auth(token))
        item = next(i for i in catalog.json()["items"] if i["slug"] == "neon-violeta")
        assert item["owned"] is True
        assert item["equipped"] is False
        assert catalog.json()["saldo"] == 150

        extrato = await api_client.get("/api/v1/creditos/extrato", headers=auth(token))
        assert extrato.status_code == 200
        extrato_body = extrato.json()
        assert extrato_body["saldo"] == 150
        assert len(extrato_body["items"]) == 2
        compra = next(e for e in extrato_body["items"] if e["delta"] < 0)
        assert compra["delta"] == -50
        assert compra["source_type"] == "cosmetico_purchase"
        assert compra["source_id"] == cosmetico_id

        async with api_client.session_factory() as session:
            ownership_count = await session.scalar(select(func.count(UsuarioCosmetico.id)))
        assert ownership_count == 1

    async def test_compra_sem_saldo_rejeita_e_nao_deixa_negativo(self, api_client):
        token, user_id = await register(api_client, "dev@example.com")
        slugs = await seed_cosmeticos(api_client)
        await creditar(api_client, user_id, 40)
        cosmetico_id = slugs["neon-violeta"]

        res = await api_client.post(
            f"/api/v1/loja/cosmeticos/{cosmetico_id}/comprar", headers=auth(token)
        )
        assert res.status_code == 409, res.text
        assert "insuficiente" in res.text.lower()

        saldo = await api_client.get("/api/v1/creditos/saldo", headers=auth(token))
        assert saldo.status_code == 200
        assert saldo.json()["saldo"] == 40

        catalog = await api_client.get("/api/v1/loja/cosmeticos", headers=auth(token))
        item = next(i for i in catalog.json()["items"] if i["slug"] == "neon-violeta")
        assert item["owned"] is False

        async with api_client.session_factory() as session:
            ownership_count = await session.scalar(select(func.count(UsuarioCosmetico.id)))
            debit_count = await session.scalar(
                select(func.count(CreditLedgerEntry.id)).where(CreditLedgerEntry.delta < 0)
            )
        assert ownership_count == 0
        assert debit_count == 0

    async def test_compra_com_saldo_exato_e_nova_compra_nao_cobra_de_novo(self, api_client):
        token, user_id = await register(api_client, "dev@example.com")
        slugs = await seed_cosmeticos(api_client)
        await creditar(api_client, user_id, 50)
        cosmetico_id = slugs["neon-violeta"]

        first = await api_client.post(
            f"/api/v1/loja/cosmeticos/{cosmetico_id}/comprar", headers=auth(token)
        )
        assert first.status_code == 200, first.text
        assert first.json()["saldo"] == 0

        second = await api_client.post(
            f"/api/v1/loja/cosmeticos/{cosmetico_id}/comprar", headers=auth(token)
        )
        assert second.status_code == 200, second.text
        assert second.json()["already_owned"] is True
        assert second.json()["saldo"] == 0

    async def test_compra_item_inexistente_retorna_404(self, api_client):
        token, _ = await register(api_client, "dev@example.com")
        await seed_cosmeticos(api_client)

        res = await api_client.post(
            f"/api/v1/loja/cosmeticos/{uuid.uuid4()}/comprar", headers=auth(token)
        )
        assert res.status_code == 404


class TestLojaEquipamentos:
    async def test_equipar_e_desequipar_sem_custo_e_troca_por_categoria(self, api_client):
        token, user_id = await register(api_client, "dev@example.com")
        slugs = await seed_cosmeticos(api_client)
        await creditar(api_client, user_id, 1000)

        for slug in ("neon-violeta", "cristal-ciano", "nebulosa-violeta"):
            compra = await api_client.post(
                f"/api/v1/loja/cosmeticos/{slugs[slug]}/comprar", headers=auth(token)
            )
            assert compra.status_code == 200, compra.text

        saldo_apos_compras = (
            await api_client.get("/api/v1/creditos/saldo", headers=auth(token))
        ).json()["saldo"]
        assert saldo_apos_compras == 1000 - 50 - 150 - 80

        equip = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": slugs["neon-violeta"]},
            headers=auth(token),
        )
        assert equip.status_code == 200, equip.text
        body = equip.json()
        assert body["moldura"]["id"] == slugs["neon-violeta"]
        assert body["capa"] is None
        assert body["efeito"] is None
        assert body["titulo"] is None

        publico = await api_client.get(f"/api/v1/loja/equipamentos/{user_id}", headers=auth(token))
        assert publico.status_code == 200, publico.text
        assert publico.json()["moldura"]["slug"] == "neon-violeta"

        troca = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": slugs["cristal-ciano"]},
            headers=auth(token),
        )
        assert troca.status_code == 200, troca.text
        assert troca.json()["moldura"]["id"] == slugs["cristal-ciano"]

        capa = await api_client.put(
            "/api/v1/loja/equipamentos/capa",
            json={"cosmetico_id": slugs["nebulosa-violeta"]},
            headers=auth(token),
        )
        assert capa.status_code == 200, capa.text
        assert capa.json()["moldura"]["slug"] == "cristal-ciano"
        assert capa.json()["capa"]["slug"] == "nebulosa-violeta"

        catalog = await api_client.get("/api/v1/loja/cosmeticos", headers=auth(token))
        by_slug = {item["slug"]: item for item in catalog.json()["items"]}
        assert by_slug["neon-violeta"]["equipped"] is False
        assert by_slug["cristal-ciano"]["equipped"] is True
        assert by_slug["nebulosa-violeta"]["equipped"] is True

        desequipar = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": None},
            headers=auth(token),
        )
        assert desequipar.status_code == 200, desequipar.text
        assert desequipar.json()["moldura"] is None
        assert desequipar.json()["capa"]["slug"] == "nebulosa-violeta"

        saldo_final = (await api_client.get("/api/v1/creditos/saldo", headers=auth(token))).json()[
            "saldo"
        ]
        assert saldo_final == saldo_apos_compras

    async def test_equipar_sem_posse_categoria_errada_ou_item_inexistente(self, api_client):
        token, _ = await register(api_client, "dev@example.com")
        outra_token, outra_id = await register(api_client, "outra@example.com")
        slugs = await seed_cosmeticos(api_client)

        sem_posse = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": slugs["neon-violeta"]},
            headers=auth(token),
        )
        assert sem_posse.status_code == 403

        await creditar(api_client, outra_id, 500)
        compra = await api_client.post(
            f"/api/v1/loja/cosmeticos/{slugs['nebulosa-violeta']}/comprar",
            headers=auth(outra_token),
        )
        assert compra.status_code == 200, compra.text

        categoria_errada = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": slugs["nebulosa-violeta"]},
            headers=auth(outra_token),
        )
        assert categoria_errada.status_code == 400

        inexistente = await api_client.put(
            "/api/v1/loja/equipamentos/moldura",
            json={"cosmetico_id": str(uuid.uuid4())},
            headers=auth(outra_token),
        )
        assert inexistente.status_code == 404

        categoria_invalida = await api_client.put(
            "/api/v1/loja/equipamentos/avatar",
            json={"cosmetico_id": None},
            headers=auth(outra_token),
        )
        assert categoria_invalida.status_code == 422

    async def test_equipamentos_exigem_autenticacao(self, api_client):
        res = await api_client.get(f"/api/v1/loja/equipamentos/{uuid.uuid4()}")
        assert res.status_code == 401
