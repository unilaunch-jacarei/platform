import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def badge_client():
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


async def register(client: AsyncClient, email: str, *, superuser: bool = False) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    if superuser:
        async with client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == email))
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


AUTOMATIC_BADGE = {
    "name": "Maratonista",
    "description": "100 horas trabalhadas",
    "icon": "⏱️",
    "grant_type": "automatic",
    "criteria_type": "hours_worked",
    "criteria_value": 100,
}

MERIT_BADGE = {
    "name": "Mentor do Semestre",
    "description": "Ajudou a turma além do esperado",
    "image_url": "https://cdn.example.com/mentor.png",
    "grant_type": "merit",
}


async def create_badge(client: AsyncClient, token: str, payload: dict):
    return await client.post("/api/v1/badges", json=payload, headers=auth(token))


class TestCatalog:
    async def test_moderador_cadastra_conquista_automatica(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)

        response = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["name"] == "Maratonista"
        assert body["grant_type"] == "automatic"
        assert body["criteria_type"] == "hours_worked"
        assert body["criteria_value"] == 100
        assert body["icon"] == "⏱️"

    async def test_moderador_cadastra_conquista_por_merito(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)

        response = await create_badge(badge_client, moderator, MERIT_BADGE)

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["grant_type"] == "merit"
        assert body["criteria_type"] is None
        assert body["criteria_value"] is None
        assert body["image_url"] == "https://cdn.example.com/mentor.png"

    async def test_nome_duplicado_retorna_409(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        assert response.status_code == 409
        assert response.json()["code"] == "conflict"

    async def test_usuario_comum_nao_cadastra(self, badge_client):
        token = await register(badge_client, "comum@example.com")

        response = await create_badge(badge_client, token, AUTOMATIC_BADGE)

        assert response.status_code == 403

    async def test_automatica_sem_criterio_retorna_422(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)

        response = await create_badge(
            badge_client,
            moderator,
            {**AUTOMATIC_BADGE, "criteria_type": None, "criteria_value": None},
        )

        assert response.status_code == 422

    async def test_merito_com_criterio_retorna_422(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)

        response = await create_badge(
            badge_client,
            moderator,
            {**MERIT_BADGE, "criteria_type": "hours_worked", "criteria_value": 10},
        )

        assert response.status_code == 422

    async def test_criterio_zero_retorna_422(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)

        response = await create_badge(
            badge_client, moderator, {**AUTOMATIC_BADGE, "criteria_value": 0}
        )

        assert response.status_code == 422

    async def test_lista_catalogo(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        await create_badge(badge_client, moderator, MERIT_BADGE)
        member = await register(badge_client, "member@example.com")

        response = await badge_client.get("/api/v1/badges", headers=auth(member))

        assert response.status_code == 200
        assert len(response.json()) == 2
        assert [item["name"] for item in response.json()] == [
            "Maratonista",
            "Mentor do Semestre",
        ]

    async def test_lista_catalogo_exige_autenticacao(self, badge_client):
        response = await badge_client.get("/api/v1/badges")
        assert response.status_code == 401

    async def test_detalha_conquista(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        created = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.get(
            f"/api/v1/badges/{created.json()['id']}", headers=auth(moderator)
        )

        assert response.status_code == 200
        assert response.json()["id"] == created.json()["id"]

    async def test_conquista_inexistente_retorna_404(self, badge_client):
        token = await register(badge_client, "comum@example.com")

        response = await badge_client.get(f"/api/v1/badges/{uuid.uuid4()}", headers=auth(token))

        assert response.status_code == 404

    async def test_atualiza_conquista(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        created = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.patch(
            f"/api/v1/badges/{created.json()['id']}",
            json={"description": "Nova descrição", "icon": "🏅"},
            headers=auth(moderator),
        )

        assert response.status_code == 200, response.text
        assert response.json()["description"] == "Nova descrição"
        assert response.json()["icon"] == "🏅"
        assert response.json()["criteria_value"] == 100

    async def test_atualizacao_incoerente_retorna_422(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        created = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.patch(
            f"/api/v1/badges/{created.json()['id']}",
            json={"grant_type": "merit"},
            headers=auth(moderator),
        )

        assert response.status_code == 422

    async def test_atualizacao_com_nome_duplicado_retorna_409(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        second = await create_badge(badge_client, moderator, MERIT_BADGE)

        response = await badge_client.patch(
            f"/api/v1/badges/{second.json()['id']}",
            json={"name": "Maratonista"},
            headers=auth(moderator),
        )

        assert response.status_code == 409

    async def test_remove_conquista(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        created = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.delete(
            f"/api/v1/badges/{created.json()['id']}", headers=auth(moderator)
        )

        assert response.status_code == 204
        assert (
            await badge_client.get(
                f"/api/v1/badges/{created.json()['id']}", headers=auth(moderator)
            )
        ).status_code == 404

    async def test_usuario_comum_nao_remove(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        created = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        member = await register(badge_client, "member@example.com")

        response = await badge_client.delete(
            f"/api/v1/badges/{created.json()['id']}", headers=auth(member)
        )

        assert response.status_code == 403


class TestAward:
    async def test_moderador_concede_automatica(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["user_id"] == member_id
        assert body["awarded_by_id"] is None
        assert body["justification"] is None
        assert body["badge"]["name"] == "Maratonista"
        assert body["awarded_at"].endswith("Z") or "+00:00" in body["awarded_at"]
        assert member

    async def test_concede_por_merito_com_justificativa(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        moderator_id = await user_id_for(badge_client, "mod@example.com")
        badge = await create_badge(badge_client, moderator, MERIT_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id, "justification": "Ajudou no mutirão"},
            headers=auth(moderator),
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["awarded_by_id"] == moderator_id
        assert body["justification"] == "Ajudou no mutirão"
        assert body["user"]["email"] == "member@example.com"

    async def test_merito_sem_justificativa_retorna_422(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, MERIT_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"

    async def test_automatica_com_justificativa_retorna_400(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id, "justification": "manual"},
            headers=auth(moderator),
        )

        assert response.status_code == 400

    async def test_concessao_duplicada_retorna_409(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        assert response.status_code == 409

    async def test_conquista_inexistente_retorna_404(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")

        response = await badge_client.post(
            f"/api/v1/badges/{uuid.uuid4()}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        assert response.status_code == 404

    async def test_usuario_inexistente_retorna_404(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": str(uuid.uuid4())},
            headers=auth(moderator),
        )

        assert response.status_code == 404

    async def test_usuario_comum_nao_concede(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)

        response = await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(member),
        )

        assert response.status_code == 403


class TestQueries:
    async def test_minhas_conquistas(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        response = await badge_client.get("/api/v1/badges/me", headers=auth(member))

        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["badge"]["name"] == "Maratonista"

    async def test_sem_conquistas_retorna_lista_vazia(self, badge_client):
        member = await register(badge_client, "member@example.com")

        response = await badge_client.get("/api/v1/badges/me", headers=auth(member))

        assert response.status_code == 200
        assert response.json() == []

    async def test_consulta_conquistas_de_outro_usuario(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        other = await register(badge_client, "other@example.com")
        other_id = await user_id_for(badge_client, "other@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": other_id},
            headers=auth(moderator),
        )

        # Qualquer participante autenticado pode ler as Badges de outro participante,
        # sem expor dados privados como e-mail.
        peer_read = await badge_client.get(
            f"/api/v1/badges/usuarios/{other_id}", headers=auth(member)
        )
        assert peer_read.status_code == 200, peer_read.text
        peer_body = peer_read.json()
        assert len(peer_body) == 1
        assert peer_body[0]["badge"]["name"] == "Maratonista"
        assert peer_body[0]["user"] is None
        assert "other@example.com" not in peer_read.text

        # O próprio usuário e o moderador continuam podendo consultar normalmente.
        self_read = await badge_client.get(
            f"/api/v1/badges/usuarios/{other_id}", headers=auth(other)
        )
        assert self_read.status_code == 200
        assert len(self_read.json()) == 1

        mod_read = await badge_client.get(
            f"/api/v1/badges/usuarios/{other_id}", headers=auth(moderator)
        )
        assert mod_read.status_code == 200
        assert mod_read.json()[0]["user"]["email"] == "other@example.com"

    async def test_lista_quem_conquistou(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, MERIT_BADGE)
        await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id, "justification": "Destaque"},
            headers=auth(moderator),
        )

        response = await badge_client.get(
            f"/api/v1/badges/{badge.json()['id']}/concedidas", headers=auth(moderator)
        )

        assert response.status_code == 200
        body = response.json()
        assert len(body) == 1
        assert body[0]["user"]["email"] == "member@example.com"
        assert body[0]["justification"] == "Destaque"
        assert body[0]["awarded_by_id"] is not None

    async def test_listagem_de_concedidas_restrita_ao_moderador(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, MERIT_BADGE)

        response = await badge_client.get(
            f"/api/v1/badges/{badge.json()['id']}/concedidas", headers=auth(member)
        )

        assert response.status_code == 403

    async def test_remover_conquista_remove_concessoes(self, badge_client):
        moderator = await register(badge_client, "mod@example.com", superuser=True)
        member = await register(badge_client, "member@example.com")
        member_id = await user_id_for(badge_client, "member@example.com")
        badge = await create_badge(badge_client, moderator, AUTOMATIC_BADGE)
        await badge_client.post(
            f"/api/v1/badges/{badge.json()['id']}/conceder",
            json={"user_id": member_id},
            headers=auth(moderator),
        )

        await badge_client.delete(f"/api/v1/badges/{badge.json()['id']}", headers=auth(moderator))
        response = await badge_client.get("/api/v1/badges/me", headers=auth(member))

        assert response.status_code == 200
        assert response.json() == []
