import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.ponto.models import TimeEntry
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def ponto_client():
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


async def register(client: AsyncClient, email: str) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


async def user_id_for(client: AsyncClient, email: str) -> str:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return str(user.id)


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_board(client: AsyncClient, token: str, title: str = "Projeto") -> str:
    response = await client.post(
        "/api/v1/boards",
        json={"title": title},
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def add_member(
    client: AsyncClient, token: str, board_id: str, user_id: str, role: str = "member"
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        json={"user_id": user_id, "role": role},
        headers=auth(token),
    )
    assert response.status_code == 201, response.text


async def start_entry(client: AsyncClient, token: str, board_id: str):
    return await client.post(
        "/api/v1/ponto/iniciar",
        json={"board_id": board_id},
        headers=auth(token),
    )


async def build_scenario(client: AsyncClient) -> dict[str, str]:
    owner = await register(client, "owner@example.com")
    dev = await register(client, "dev@example.com")
    viewer = await register(client, "viewer@example.com")
    outsider = await register(client, "outsider@example.com")

    board_id = await create_board(client, owner, "Projeto Alfa")
    await add_member(client, owner, board_id, await user_id_for(client, "dev@example.com"))
    await add_member(
        client, owner, board_id, await user_id_for(client, "viewer@example.com"), "viewer"
    )

    return {
        "owner": owner,
        "dev": dev,
        "viewer": viewer,
        "outsider": outsider,
        "board_id": board_id,
    }


async def backdate_open_entry(client: AsyncClient, seconds: int) -> None:
    async with client.session_factory() as session:
        entry = await session.scalar(select(TimeEntry).where(TimeEntry.ended_at.is_(None)))
        assert entry is not None
        entry.started_at = datetime.now(UTC) - timedelta(seconds=seconds)
        await session.commit()


class TestStart:
    async def test_inicia_registro_aberto(self, ponto_client):
        scenario = await build_scenario(ponto_client)

        response = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "open"
        assert body["board_id"] == scenario["board_id"]
        assert body["board_title"] == "Projeto Alfa"
        assert body["ended_at"] is None
        assert body["duration_seconds"] >= 0

    async def test_reinicio_no_mesmo_projeto_e_idempotente(self, ponto_client):
        scenario = await build_scenario(ponto_client)

        first = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])
        second = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        assert second.status_code == 201
        assert second.json()["id"] == first.json()["id"]

    async def test_conflito_quando_ja_existe_registro_em_outro_projeto(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        other_board = await create_board(ponto_client, scenario["owner"], "Projeto Beta")
        await add_member(
            ponto_client,
            scenario["owner"],
            other_board,
            await user_id_for(ponto_client, "dev@example.com"),
        )
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await start_entry(ponto_client, scenario["dev"], other_board)

        assert response.status_code == 409
        assert response.json()["code"] == "conflict"

    async def test_visitante_nao_pode_marcar_ponto(self, ponto_client):
        scenario = await build_scenario(ponto_client)

        response = await start_entry(ponto_client, scenario["viewer"], scenario["board_id"])

        assert response.status_code == 403
        assert response.json()["code"] == "forbidden"

    async def test_nao_membro_nao_pode_marcar_ponto(self, ponto_client):
        scenario = await build_scenario(ponto_client)

        response = await start_entry(ponto_client, scenario["outsider"], scenario["board_id"])

        assert response.status_code == 403

    async def test_projeto_inexistente_retorna_404(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        response = await start_entry(ponto_client, token, str(uuid.uuid4()))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_payload_invalido_retorna_422(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        response = await ponto_client.post(
            "/api/v1/ponto/iniciar",
            json={"board_id": "nao-e-uuid"},
            headers=auth(token),
        )

        assert response.status_code == 422

    async def test_exige_autenticacao(self, ponto_client):
        response = await ponto_client.get("/api/v1/ponto/ativo")
        assert response.status_code == 401


class TestActive:
    async def test_sem_registro_retorna_nulo(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        response = await ponto_client.get("/api/v1/ponto/ativo", headers=auth(token))

        assert response.status_code == 200
        assert response.json() is None

    async def test_retorna_registro_aberto(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        created = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.get("/api/v1/ponto/ativo", headers=auth(scenario["dev"]))

        assert response.status_code == 200
        assert response.json()["id"] == created.json()["id"]

    async def test_duracao_ao_vivo_cresce(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])
        await backdate_open_entry(ponto_client, 5000)

        response = await ponto_client.get("/api/v1/ponto/ativo", headers=auth(scenario["dev"]))

        assert response.json()["duration_seconds"] >= 5000


class TestClose:
    async def test_encerra_registro_ativo_e_calcula_duracao(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])
        await backdate_open_entry(ponto_client, 90)

        response = await ponto_client.post("/api/v1/ponto/encerrar", headers=auth(scenario["dev"]))

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["status"] == "closed"
        assert body["ended_at"] is not None
        assert body["duration_seconds"] >= 90
        assert body["duration_seconds"] < 120

    async def test_encerrar_sem_registro_aberto_retorna_404(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        response = await ponto_client.post("/api/v1/ponto/encerrar", headers=auth(token))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_encerrar_por_id(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        created = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.post(
            f"/api/v1/ponto/registros/{created.json()['id']}/encerrar",
            headers=auth(scenario["dev"]),
        )

        assert response.status_code == 200
        assert response.json()["status"] == "closed"

    async def test_encerrar_por_id_e_idempotente(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        created = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        first = await ponto_client.post(
            f"/api/v1/ponto/registros/{created.json()['id']}/encerrar",
            headers=auth(scenario["dev"]),
        )
        second = await ponto_client.post(
            f"/api/v1/ponto/registros/{created.json()['id']}/encerrar",
            headers=auth(scenario["dev"]),
        )

        assert second.status_code == 200
        assert second.json() == first.json()

    async def test_nao_encerra_registro_de_outro_usuario(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        created = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.post(
            f"/api/v1/ponto/registros/{created.json()['id']}/encerrar",
            headers=auth(scenario["owner"]),
        )

        assert response.status_code == 404

    async def test_registro_inexistente_retorna_404(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        response = await ponto_client.post(
            f"/api/v1/ponto/registros/{uuid.uuid4()}/encerrar",
            headers=auth(token),
        )

        assert response.status_code == 404

    async def test_encerramento_com_inicio_no_futuro_nao_gera_duracao_negativa(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        created = await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        async with ponto_client.session_factory() as session:
            entry = await session.get(TimeEntry, uuid.UUID(created.json()["id"]))
            entry.started_at = datetime.now(UTC) + timedelta(hours=1)
            await session.commit()

        response = await ponto_client.post("/api/v1/ponto/encerrar", headers=auth(scenario["dev"]))

        assert response.status_code == 200
        assert response.json()["duration_seconds"] == 0


class TestHistory:
    async def test_lista_registros_do_mais_recente_para_o_mais_antigo(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])
        await ponto_client.post("/api/v1/ponto/encerrar", headers=auth(scenario["dev"]))
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.get("/api/v1/ponto/registros", headers=auth(scenario["dev"]))

        assert response.status_code == 200
        body = response.json()
        assert len(body["entries"]) == 2
        assert body["entries"][0]["status"] == "open"
        assert body["entries"][1]["status"] == "closed"
        assert body["total_duration_seconds"] == sum(
            entry["duration_seconds"] for entry in body["entries"]
        )

    async def test_historico_nao_vaza_registros_de_outros_usuarios(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.get(
            "/api/v1/ponto/registros", headers=auth(scenario["owner"])
        )

        assert response.status_code == 200
        assert response.json()["entries"] == []
        assert response.json()["total_duration_seconds"] == 0

    async def test_limite_do_historico(self, ponto_client):
        scenario = await build_scenario(ponto_client)
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])
        await backdate_open_entry(ponto_client, 30)
        await ponto_client.post("/api/v1/ponto/encerrar", headers=auth(scenario["dev"]))
        await start_entry(ponto_client, scenario["dev"], scenario["board_id"])

        response = await ponto_client.get(
            "/api/v1/ponto/registros?limit=1", headers=auth(scenario["dev"])
        )

        assert response.status_code == 200
        assert len(response.json()["entries"]) == 1

    async def test_limite_fora_da_faixa_retorna_422(self, ponto_client):
        token = await register(ponto_client, "solo@example.com")

        assert (
            await ponto_client.get("/api/v1/ponto/registros?limit=0", headers=auth(token))
        ).status_code == 422
        assert (
            await ponto_client.get("/api/v1/ponto/registros?limit=201", headers=auth(token))
        ).status_code == 422
