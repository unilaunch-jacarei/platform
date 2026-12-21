"""Testes da Presença do próprio usuário (#180).

A Presença é um indicador ao vivo do que o participante está fazendo na
plataforma. Por enquanto o backend guarda apenas o estado escolhido pela
pessoa (Online / Focado / Invisível), exposto em ``GET/PATCH /usuarios/me/presenca``.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.presenca.schemas import PresencaUpdate
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "PresencaPassword123!"


@pytest_asyncio.fixture
async def presenca_client():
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


async def register_and_login(client: AsyncClient, email: str) -> str:
    payload = {"email": email, "password": PASSWORD, "nome": email.split("@")[0]}
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


class TestPresencaPropria:
    @pytest.mark.asyncio
    async def test_presenca_comeca_online(self, presenca_client):
        token = await register_and_login(presenca_client, "ana@unilaunch.org")

        response = await presenca_client.get("/api/v1/usuarios/me/presenca", headers=auth(token))

        assert response.status_code == 200, response.text
        assert response.json() == {"estado": "online"}

    @pytest.mark.asyncio
    async def test_patch_altera_e_persiste_o_estado(self, presenca_client):
        token = await register_and_login(presenca_client, "bia@unilaunch.org")

        patch = await presenca_client.patch(
            "/api/v1/usuarios/me/presenca", json={"estado": "focado"}, headers=auth(token)
        )
        assert patch.status_code == 200, patch.text
        assert patch.json() == {"estado": "focado"}

        get = await presenca_client.get("/api/v1/usuarios/me/presenca", headers=auth(token))
        assert get.status_code == 200, get.text
        assert get.json() == {"estado": "focado"}

    @pytest.mark.asyncio
    async def test_invisivel_e_aceito(self, presenca_client):
        token = await register_and_login(presenca_client, "carla@unilaunch.org")

        response = await presenca_client.patch(
            "/api/v1/usuarios/me/presenca", json={"estado": "invisivel"}, headers=auth(token)
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"estado": "invisivel"}

    @pytest.mark.asyncio
    async def test_estado_invalido_recusado(self, presenca_client):
        token = await register_and_login(presenca_client, "diego@unilaunch.org")

        response = await presenca_client.patch(
            "/api/v1/usuarios/me/presenca", json={"estado": "dormindo"}, headers=auth(token)
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_sem_token_recusado(self, presenca_client):
        response = await presenca_client.get("/api/v1/usuarios/me/presenca")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_usuario_novo_nasce_online(self, presenca_client):
        await register_and_login(presenca_client, "eva@unilaunch.org")
        async with presenca_client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == "eva@unilaunch.org"))
            assert user is not None
            assert user.presenca == "online"


def test_schema_de_presenca_rejeita_estado_desconhecido():
    with pytest.raises(ValidationError):
        PresencaUpdate(estado="offline")
