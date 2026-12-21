"""Testes de Conexões assimétricas (#179).

Conexão é um vínculo social assimétrico: qualquer membro segue outro sem
aprovação. Colegas de Projeto são conexões naturais, derivadas da lista de
membros dos Projetos que participo — sem linha na tabela ``conexoes``.
"""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.conexoes.models import Conexao
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "ConexoesPassword123!"


@pytest_asyncio.fixture
async def conexoes_client():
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


async def register_and_login(client: AsyncClient, email: str) -> dict:
    payload = {"email": email, "password": PASSWORD, "nome": email.split("@")[0]}
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return {
        "token": login.json()["access_token"],
        "id": response.json()["id"],
        "email": email,
    }


async def create_project(client: AsyncClient, token: str, title: str = "Projeto") -> str:
    response = await client.post("/api/v1/boards", json={"title": title}, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def add_member(client: AsyncClient, token: str, board_id: str, user_id: str) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        json={"user_id": user_id, "role": "member"},
        headers=auth(token),
    )
    assert response.status_code == 201, response.text


async def conexao_rows(client: AsyncClient) -> int:
    async with client.session_factory() as session:
        return await session.scalar(select(func.count()).select_from(Conexao)) or 0


async def user_by_email(client: AsyncClient, email: str) -> User:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return user


class TestSeguir:
    @pytest.mark.asyncio
    async def test_seguir_cria_conexao_e_marca_seguindo(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")

        response = await conexoes_client.post(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )

        assert response.status_code == 200
        body = response.json()
        assert body["seguindo"] is True
        assert body["usuario"]["id"] == bia["id"]
        assert await conexao_rows(conexoes_client) == 1

    @pytest.mark.asyncio
    async def test_seguir_e_idempotente(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        url = f"/api/v1/usuarios/{bia['id']}/seguir"

        first = await conexoes_client.post(url, headers=auth(ana["token"]))
        second = await conexoes_client.post(url, headers=auth(ana["token"]))

        assert first.status_code == 200
        assert second.status_code == 200
        assert second.json()["seguindo"] is True
        assert await conexao_rows(conexoes_client) == 1

    @pytest.mark.asyncio
    async def test_nao_pode_seguir_a_si_mesmo(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")

        response = await conexoes_client.post(
            f"/api/v1/usuarios/{ana['id']}/seguir", headers=auth(ana["token"])
        )

        assert response.status_code == 422
        assert await conexao_rows(conexoes_client) == 0

    @pytest.mark.asyncio
    async def test_seguir_usuario_inexistente_retorna_404(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")

        response = await conexoes_client.post(
            f"/api/v1/usuarios/{uuid.uuid4()}/seguir", headers=auth(ana["token"])
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_seguir_exige_autenticacao(self, conexoes_client):
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")

        response = await conexoes_client.post(f"/api/v1/usuarios/{bia['id']}/seguir")

        assert response.status_code == 401


class TestDeixarDeSeguir:
    @pytest.mark.asyncio
    async def test_deixar_de_seguir_remove_conexao(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        url = f"/api/v1/usuarios/{bia['id']}/seguir"
        await conexoes_client.post(url, headers=auth(ana["token"]))

        response = await conexoes_client.delete(url, headers=auth(ana["token"]))

        assert response.status_code == 204
        assert await conexao_rows(conexoes_client) == 0

    @pytest.mark.asyncio
    async def test_deixar_de_seguir_e_idempotente(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        url = f"/api/v1/usuarios/{bia['id']}/seguir"

        response = await conexoes_client.delete(url, headers=auth(ana["token"]))

        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_deixar_de_seguir_nao_afeta_conexao_reversa(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        await conexoes_client.post(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )
        await conexoes_client.post(
            f"/api/v1/usuarios/{ana['id']}/seguir", headers=auth(bia["token"])
        )

        await conexoes_client.delete(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )

        assert await conexao_rows(conexoes_client) == 1


class TestListarConexoes:
    @pytest.mark.asyncio
    async def test_lista_quem_sigo_quem_me_segue_e_colegas(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        caio = await register_and_login(conexoes_client, "caio@unilaunch.org")
        davi = await register_and_login(conexoes_client, "davi@unilaunch.org")

        board = await create_project(conexoes_client, ana["token"], "Projeto A")
        await add_member(conexoes_client, ana["token"], board, caio["id"])

        await conexoes_client.post(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )
        await conexoes_client.post(
            f"/api/v1/usuarios/{davi['id']}/seguir", headers=auth(ana["token"])
        )
        await conexoes_client.get("/api/v1/usuarios/me", headers=auth(ana["token"]))

        response = await conexoes_client.get(
            "/api/v1/usuarios/me/conexoes", headers=auth(ana["token"])
        )

        assert response.status_code == 200
        body = response.json()
        seguindo = {item["id"] for item in body["seguindo"]}
        seguidores = {item["id"] for item in body["seguidores"]}
        colegas = {item["id"] for item in body["colegas"]}
        assert seguindo == {bia["id"], davi["id"]}
        assert seguidores == set()
        assert colegas == {caio["id"]}

    @pytest.mark.asyncio
    async def test_colegas_nao_duplicam_linhas_em_conexoes(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        caio = await register_and_login(conexoes_client, "caio@unilaunch.org")
        board = await create_project(conexoes_client, ana["token"], "Projeto A")
        await add_member(conexoes_client, ana["token"], board, caio["id"])

        await conexoes_client.get("/api/v1/usuarios/me/conexoes", headers=auth(ana["token"]))

        assert await conexao_rows(conexoes_client) == 0

    @pytest.mark.asyncio
    async def test_seguidor_aparece_na_lista_de_seguidores(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        await conexoes_client.post(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )

        response = await conexoes_client.get(
            "/api/v1/usuarios/me/conexoes", headers=auth(bia["token"])
        )

        assert response.status_code == 200
        body = response.json()
        assert [item["id"] for item in body["seguidores"]] == [ana["id"]]
        assert [item["id"] for item in body["seguindo"]] == []

    @pytest.mark.asyncio
    async def test_perfil_publico_informa_se_estou_seguindo(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        await conexoes_client.post(
            f"/api/v1/usuarios/{bia['id']}/seguir", headers=auth(ana["token"])
        )

        response = await conexoes_client.get(
            f"/api/v1/usuarios/{bia['id']}/conexoes", headers=auth(ana["token"])
        )

        assert response.status_code == 200
        body = response.json()
        assert body["usuario"]["id"] == bia["id"]
        assert body["seguindo"] is True
        assert body["me_segue"] is False

        reverse = await conexoes_client.get(
            f"/api/v1/usuarios/{bia['id']}/conexoes", headers=auth(bia["token"])
        )
        assert reverse.json()["seguindo"] is False

    @pytest.mark.asyncio
    async def test_seguir_a_si_mesmo_no_delete_e_rejeitado(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")

        response = await conexoes_client.delete(
            f"/api/v1/usuarios/{ana['id']}/seguir", headers=auth(ana["token"])
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_estado_indica_que_o_alvo_me_segue(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")
        bia = await register_and_login(conexoes_client, "bia@unilaunch.org")
        await conexoes_client.post(
            f"/api/v1/usuarios/{ana['id']}/seguir", headers=auth(bia["token"])
        )

        response = await conexoes_client.get(
            f"/api/v1/usuarios/{bia['id']}/conexoes", headers=auth(ana["token"])
        )

        assert response.status_code == 200
        body = response.json()
        assert body["seguindo"] is False
        assert body["me_segue"] is True

    @pytest.mark.asyncio
    async def test_deixar_de_seguir_usuario_inexistente_retorna_404(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")

        response = await conexoes_client.delete(
            f"/api/v1/usuarios/{uuid.uuid4()}/seguir", headers=auth(ana["token"])
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_lista_conexoes_exige_autenticacao(self, conexoes_client):
        response = await conexoes_client.get("/api/v1/usuarios/me/conexoes")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_usuario_inexistente_retorna_404(self, conexoes_client):
        ana = await register_and_login(conexoes_client, "ana@unilaunch.org")

        response = await conexoes_client.get(
            f"/api/v1/usuarios/{uuid.uuid4()}/conexoes", headers=auth(ana["token"])
        )

        assert response.status_code == 404
