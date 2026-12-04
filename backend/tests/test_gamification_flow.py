"""Testes de integração do sistema de ponto, horas e conquistas.

Cobrem o fluxo completo: registro de horas, cálculo de duração, consolidação
por projeto, desbloqueio automático de badges, concessão por mérito e a
ordenação do ranking de horas por projeto.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pytest import approx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.companion.models import WorkSession
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def game_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
        WORK_SESSION_STALE_SECONDS=300,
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


async def register(client: AsyncClient, email: str, *, superuser: bool = False) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    if superuser:
        async with client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == email))
            assert user is not None
            user.is_superuser = True
            await session.commit()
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


async def create_board(client: AsyncClient, token: str, title: str = "Projeto") -> dict:
    response = await client.post(
        "/api/v1/boards",
        headers=auth(token),
        json={"title": title, "description": "Projeto de teste"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_member(
    client: AsyncClient, owner_token: str, board_id: str, user_id: str, role: str = "member"
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        headers=auth(owner_token),
        json={"user_id": user_id, "role": role},
    )
    assert response.status_code == 201, response.text


async def create_task(
    client: AsyncClient, owner_token: str, board: dict, title: str, assignee_id: str
) -> dict:
    column = next(item for item in board["columns"] if item["status"] == "in_progress")
    response = await client.post(
        "/api/v1/boards/tasks",
        headers=auth(owner_token),
        json={"column_id": column["id"], "title": title, "assignee_id": assignee_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def start_session(client: AsyncClient, token: str, task_id: str) -> dict:
    response = await client.post(
        "/api/v1/companion/sessions",
        headers=auth(token),
        json={"task_id": task_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def finish_session(client: AsyncClient, token: str, task_id: str, seconds: int) -> dict:
    """Inicia a sessão, recua o início e encerra para obter uma duração conhecida."""
    session = await start_session(client, token, task_id)
    session_id = uuid.UUID(session["id"])
    async with client.session_factory() as db:
        work_session = await db.get(WorkSession, session_id)
        assert work_session is not None
        work_session.started_at = datetime.now(UTC) - timedelta(seconds=seconds)
        work_session.last_heartbeat_at = datetime.now(UTC)
        await db.commit()

    response = await client.post(
        f"/api/v1/companion/sessions/{session_id}/stop", headers=auth(token)
    )
    assert response.status_code == 200, response.text
    return response.json()


async def create_badge(client: AsyncClient, token: str, payload: dict) -> dict:
    response = await client.post("/api/v1/badges", headers=auth(token), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def project_scenario(
    client: AsyncClient, email: str = "dev@example.com", title: str = "Projeto Alfa"
) -> dict:
    slug = title.lower().replace(" ", "-")
    owner_email = f"owner-{slug}@example.com"
    dev_email = f"{email.split('@')[0]}-{slug}@example.com"
    owner = await register(client, owner_email)
    dev = await register(client, dev_email)
    dev_id = await user_id_for(client, dev_email)
    board = await create_board(client, owner, title)
    await add_member(client, owner, board["id"], dev_id)
    task = await create_task(client, owner, board, f"Tarefa {title}", dev_id)
    return {
        "owner": owner,
        "dev": dev,
        "dev_id": dev_id,
        "board": board,
        "task": task,
    }


class TestCompanionCalculations:
    async def test_calcula_duracao_e_consolida_por_projeto(self, game_client):
        scenario = await project_scenario(game_client)
        first = await finish_session(game_client, scenario["dev"], scenario["task"]["id"], 3600)
        assert first["duration_seconds"] == approx(3600, abs=10)

        second = await finish_session(game_client, scenario["dev"], scenario["task"]["id"], 1800)
        assert second["duration_seconds"] == approx(1800, abs=10)

        hours = await game_client.get("/api/v1/companion/hours", headers=auth(scenario["dev"]))
        assert hours.status_code == 200
        [total] = hours.json()
        assert total["board_id"] == scenario["board"]["id"]
        assert total["sessions_count"] == 2
        assert total["total_duration_seconds"] == approx(5400, abs=20)

    async def test_sessao_ativa_nao_entra_no_acumulado(self, game_client):
        scenario = await project_scenario(game_client)
        await finish_session(game_client, scenario["dev"], scenario["task"]["id"], 600)
        await start_session(game_client, scenario["dev"], scenario["task"]["id"])

        hours = await game_client.get("/api/v1/companion/hours", headers=auth(scenario["dev"]))
        [total] = hours.json()
        assert total["sessions_count"] == 1
        assert total["total_duration_seconds"] == approx(600, abs=10)


class TestAutomaticBadges:
    async def test_desbloqueia_badge_global_por_horas_e_e_idempotente(self, game_client):
        moderator = await register(game_client, "mod@example.com", superuser=True)
        scenario = await project_scenario(game_client)
        badge = await create_badge(
            game_client,
            moderator,
            {
                "name": "Primeira Hora",
                "grant_type": "automatic",
                "criteria_type": "hours_worked",
                "criteria_value": 1,
            },
        )
        await finish_session(game_client, scenario["dev"], scenario["task"]["id"], 3600)

        progress = await game_client.get(
            "/api/v1/badges/me/progresso", headers=auth(scenario["dev"])
        )
        assert progress.status_code == 200
        achievement = next(
            item for item in progress.json()["achievements"] if item["badge"]["id"] == badge["id"]
        )
        assert achievement["award_id"] is None
        assert achievement["completed_seconds"] == approx(3610, abs=10)
        assert achievement["target_seconds"] == 3600

        first = await game_client.post("/api/v1/badges/me/progresso", headers=auth(scenario["dev"]))
        assert first.status_code == 200, first.text
        [earned] = first.json()["newly_earned"]
        assert earned["badge"]["id"] == badge["id"]
        assert earned["award_id"] is not None

        second = await game_client.post(
            "/api/v1/badges/me/progresso", headers=auth(scenario["dev"])
        )
        assert second.json()["newly_earned"] == []
        assert (
            next(
                item for item in second.json()["achievements"] if item["badge"]["id"] == badge["id"]
            )["award_id"]
            == earned["award_id"]
        )

        mine = await game_client.get("/api/v1/badges/me", headers=auth(scenario["dev"]))
        assert len(mine.json()) == 1
        assert mine.json()[0]["signature"]
        assert mine.json()[0]["signature_algorithm"] == "ed25519"

    async def test_abaixo_do_criterio_nao_desbloqueia(self, game_client):
        moderator = await register(game_client, "mod@example.com", superuser=True)
        scenario = await project_scenario(game_client)
        badge = await create_badge(
            game_client,
            moderator,
            {
                "name": "Duas Horas",
                "grant_type": "automatic",
                "criteria_type": "hours_worked",
                "criteria_value": 2,
            },
        )
        await finish_session(game_client, scenario["dev"], scenario["task"]["id"], 3610)

        first = await game_client.post("/api/v1/badges/me/progresso", headers=auth(scenario["dev"]))
        assert first.json()["newly_earned"] == []
        achievement = next(
            item for item in first.json()["achievements"] if item["badge"]["id"] == badge["id"]
        )
        assert achievement["award_id"] is None
        assert achievement["completed_seconds"] == approx(3610, abs=10)
        assert achievement["target_seconds"] == 7200

    async def test_badge_de_projeto_conta_somente_as_horas_do_projeto(self, game_client):
        owner = await register(game_client, "owner@example.com")
        dev = await register(game_client, "dev@example.com")
        dev_id = await user_id_for(game_client, "dev@example.com")

        first_board = await create_board(game_client, owner, "Projeto A")
        second_board = await create_board(game_client, owner, "Projeto B")
        await add_member(game_client, owner, first_board["id"], dev_id)
        await add_member(game_client, owner, second_board["id"], dev_id)
        first_task = await create_task(game_client, owner, first_board, "Entrega A", dev_id)
        second_task = await create_task(game_client, owner, second_board, "Entrega B", dev_id)

        badge = await create_badge(
            game_client,
            owner,
            {
                "name": "Uma Hora no Projeto A",
                "board_id": first_board["id"],
                "grant_type": "automatic",
                "criteria_type": "hours_worked",
                "criteria_value": 1,
            },
        )

        # Horas no projeto B não desbloqueiam a badge do projeto A.
        await finish_session(game_client, dev, second_task["id"], 3610)
        outside = await game_client.post("/api/v1/badges/me/progresso", headers=auth(dev))
        assert outside.json()["newly_earned"] == []
        achievement = next(
            item for item in outside.json()["achievements"] if item["badge"]["id"] == badge["id"]
        )
        assert achievement["award_id"] is None
        assert achievement["completed_seconds"] == 0

        # Horas no projeto A desbloqueiam.
        await finish_session(game_client, dev, first_task["id"], 3610)
        inside = await game_client.post("/api/v1/badges/me/progresso", headers=auth(dev))
        [earned] = inside.json()["newly_earned"]
        assert earned["badge"]["id"] == badge["id"]
        assert earned["board_title"] == "Projeto A"


class TestMeritAwards:
    async def test_moderador_concede_com_justificativa_e_certificado(self, game_client):
        moderator = await register(game_client, "mod@example.com", superuser=True)
        moderator_id = await user_id_for(game_client, "mod@example.com")
        dev = await register(game_client, "dev@example.com")
        dev_id = await user_id_for(game_client, "dev@example.com")
        badge = await create_badge(
            game_client,
            moderator,
            {"name": "Mentor", "grant_type": "merit", "description": "Ajuda relevante"},
        )

        awarded = await game_client.post(
            f"/api/v1/badges/{badge['id']}/conceder",
            headers=auth(moderator),
            json={"user_id": dev_id, "justification": "Ajudou a comunidade"},
        )
        assert awarded.status_code == 201, awarded.text
        award = awarded.json()
        assert award["awarded_by_id"] == moderator_id
        assert award["justification"] == "Ajudou a comunidade"
        assert award["signature"]

        certificate = await game_client.get(
            f"/api/v1/badges/concessoes/{award['id']}/certificado", headers=auth(dev)
        )
        assert certificate.status_code == 200
        assert certificate.json()["valid"] is True
        assert certificate.json()["payload"]["justification"] == "Ajudou a comunidade"

        duplicate = await game_client.post(
            f"/api/v1/badges/{badge['id']}/conceder",
            headers=auth(moderator),
            json={"user_id": dev_id, "justification": "De novo"},
        )
        assert duplicate.status_code == 409

        forbidden = await game_client.post(
            f"/api/v1/badges/{badge['id']}/conceder",
            headers=auth(dev),
            json={"user_id": dev_id, "justification": "Eu mesmo"},
        )
        assert forbidden.status_code == 403


class TestRankingOrder:
    async def test_horas_do_projeto_ordenadas_por_total(self, game_client):
        owner = await register(game_client, "owner@example.com")
        first = await register(game_client, "first@example.com")
        second = await register(game_client, "second@example.com")
        first_id = await user_id_for(game_client, "first@example.com")
        second_id = await user_id_for(game_client, "second@example.com")
        board = await create_board(game_client, owner)
        await add_member(game_client, owner, board["id"], first_id)
        await add_member(game_client, owner, board["id"], second_id)
        first_task = await create_task(game_client, owner, board, "Tarefa 1", first_id)
        second_task = await create_task(game_client, owner, board, "Tarefa 2", second_id)

        await finish_session(game_client, first, first_task["id"], 7200)
        await finish_session(game_client, second, second_task["id"], 3600)

        ranking = await game_client.get(
            f"/api/v1/companion/boards/{board['id']}/hours", headers=auth(owner)
        )
        assert ranking.status_code == 200, ranking.text
        body = ranking.json()
        assert [member["user"]["email"] for member in body["members"]] == [
            "first@example.com",
            "second@example.com",
        ]
        assert body["members"][0]["total_duration_seconds"] == approx(7200, abs=20)
        assert body["members"][1]["total_duration_seconds"] == approx(3600, abs=20)
        assert body["total_duration_seconds"] == approx(10800, abs=40)

        forbidden = await game_client.get(
            f"/api/v1/companion/boards/{board['id']}/hours", headers=auth(first)
        )
        assert forbidden.status_code == 403
