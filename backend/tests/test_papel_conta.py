"""Testes do Papel de conta (#173): rotas e manager.

O papel de conta (desenvolvedor | cliente | gerente) é persistido no usuário e
coexiste com o papel por Projeto (owner | admin | member | viewer): um Gerente
pode ser ``member`` em outro Projeto.
"""

import pytest
import pytest_asyncio
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import BoardMember
from backend.domains.usuarios.manager import UserManager
from backend.domains.usuarios.models import PapelConta, User
from backend.domains.usuarios.schemas import UserCreate
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaValida12345"


@pytest_asyncio.fixture
async def papel_client():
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


async def register_and_login(
    client: AsyncClient, email: str, papel_conta: str | None = None
) -> dict:
    payload = {"email": email, "password": PASSWORD, "nome": email.split("@")[0]}
    if papel_conta is not None:
        payload["papel_conta"] = papel_conta
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return {
        "token": login.json()["access_token"],
        "user": response.json(),
    }


# --- Rota: cadastro e /usuarios/me ---


@pytest.mark.asyncio
async def test_register_accepts_each_account_role(papel_client: AsyncClient):
    for papel in ("desenvolvedor", "cliente", "gerente"):
        result = await register_and_login(papel_client, f"{papel}@unilaunch.org", papel)
        assert result["user"]["papel_conta"] == papel


@pytest.mark.asyncio
async def test_register_rejects_unknown_account_role(papel_client: AsyncClient):
    response = await papel_client.post(
        "/api/v1/auth/register",
        json={
            "email": "invalido@unilaunch.org",
            "password": PASSWORD,
            "nome": "Inválido",
            "papel_conta": "moderador",
        },
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_me_and_patch_keep_account_role(papel_client: AsyncClient):
    result = await register_and_login(papel_client, "gerente@unilaunch.org", "gerente")
    headers = auth(result["token"])

    me = await papel_client.get("/api/v1/usuarios/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["papel_conta"] == "gerente"

    patch = await papel_client.patch(
        "/api/v1/usuarios/me", headers=headers, json={"nome": "Novo Nome"}
    )
    assert patch.status_code == 200
    assert patch.json()["nome"] == "Novo Nome"
    assert patch.json()["papel_conta"] == "gerente"

    change = await papel_client.patch(
        "/api/v1/usuarios/me", headers=headers, json={"papel_conta": "cliente"}
    )
    assert change.status_code == 200
    assert change.json()["papel_conta"] == "cliente"


# --- Manager ---


@pytest_asyncio.fixture
async def papel_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _manager(session: AsyncSession) -> UserManager:
    user_db = SQLAlchemyUserDatabase(session, User)
    return UserManager(user_db, Settings(_env_file=None, ENVIRONMENT="testing"))


@pytest.mark.asyncio
async def test_user_manager_persists_account_role(papel_session):
    async with papel_session() as session:
        manager = _manager(session)
        created = await manager.create(
            UserCreate(
                email="gerente-mgr@unilaunch.org",
                password=PASSWORD,
                nome="Gerente Manager",
                papel_conta=PapelConta.GERENTE,
            )
        )
        await session.commit()

        assert created.papel_conta == PapelConta.GERENTE

        stored = await session.scalar(select(User).where(User.email == "gerente-mgr@unilaunch.org"))
        assert stored is not None
        assert stored.papel_conta == "gerente"


@pytest.mark.asyncio
async def test_user_manager_defaults_account_role(papel_session):
    async with papel_session() as session:
        manager = _manager(session)
        created = await manager.create(
            UserCreate(email="dev-mgr@unilaunch.org", password=PASSWORD, nome="Dev")
        )
        await session.commit()

        assert created.papel_conta == PapelConta.DESENVOLVEDOR


# --- Coexistência com o papel por Projeto ---


@pytest.mark.asyncio
async def test_gerente_can_be_member_in_another_project(papel_client: AsyncClient):
    gerente = await register_and_login(papel_client, "gerente@unilaunch.org", "gerente")
    dono = await register_and_login(papel_client, "dono@unilaunch.org")
    gerente_headers = auth(gerente["token"])

    created = await papel_client.post(
        "/api/v1/boards",
        json={"title": "Projeto do Gerente"},
        headers=gerente_headers,
    )
    assert created.status_code == 201, created.text
    board_id = created.json()["id"]

    # O Gerente é owner do próprio Projeto...
    members = await papel_client.get(f"/api/v1/boards/{board_id}/members", headers=gerente_headers)
    assert members.status_code == 200
    assert any(
        member["user_id"] == gerente["user"]["id"] and member["role"] == "owner"
        for member in members.json()
    )

    # ...mas entra como member de um Projeto de outra pessoa.
    other = await papel_client.post(
        "/api/v1/boards",
        json={"title": "Projeto do Dono"},
        headers=auth(dono["token"]),
    )
    assert other.status_code == 201, other.text
    other_id = other.json()["id"]

    added = await papel_client.post(
        f"/api/v1/boards/{other_id}/members",
        json={"user_id": gerente["user"]["id"], "role": "member"},
        headers=auth(dono["token"]),
    )
    assert added.status_code == 201, added.text
    assert added.json()["role"] == "member"

    async with papel_client.session_factory() as session:
        membership = await session.scalar(
            select(BoardMember).where(
                BoardMember.board_id == other_id,
                BoardMember.user_id == gerente["user"]["id"],
            )
        )
        assert membership is not None
        assert membership.role == "member"

    # O papel de conta continua sendo gerente.
    me = await papel_client.get("/api/v1/usuarios/me", headers=gerente_headers)
    assert me.status_code == 200
    assert me.json()["papel_conta"] == "gerente"
