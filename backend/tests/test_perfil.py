import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.leads.models import AcademicCourse, CatalogStatus
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaPerfil12345"


@pytest_asyncio.fixture
async def perfil_client():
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
        client.settings = settings
        client.session_factory = factory
        yield client
    await engine.dispose()
    limiter.reset()


async def register(client: AsyncClient, email: str, nome: str) -> str:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": nome},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_course(
    client: AsyncClient,
    name: str,
    status: CatalogStatus = CatalogStatus.APPROVED,
) -> uuid.UUID:
    async with client.session_factory() as session:
        course = AcademicCourse(
            name=name,
            normalized_name=name.casefold(),
            status=status,
        )
        session.add(course)
        await session.commit()
        return course.id


async def user_id_for(client: AsyncClient, email: str) -> uuid.UUID:
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.id


async def test_perfil_requires_authentication(perfil_client: AsyncClient) -> None:
    read = await perfil_client.get("/api/v1/usuarios/me/perfil")
    assert read.status_code == 401

    update = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        json={"nome": "Sem Sessão"},
    )
    assert update.status_code == 401


async def test_reads_own_profile_with_empty_academic_data(perfil_client: AsyncClient) -> None:
    email = "leitura@example.com"
    token = await register(perfil_client, email, "Pessoa da Leitura")

    response = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(token))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["nome"] == "Pessoa da Leitura"
    assert body["email"] == email
    assert body["curso"] is None
    assert body["semestre"] is None
    assert body["bio"] is None
    assert body["created_at"] is not None
    assert body["updated_at"] is not None


async def test_updates_name_and_academic_data(perfil_client: AsyncClient) -> None:
    course_id = await create_course(perfil_client, "Ciência da Computação")
    token = await register(perfil_client, "atualiza@example.com", "Nome Antigo")

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={
            "nome": "  Nome Novo  ",
            "curso_id": str(course_id),
            "semestre": 4,
            "bio": "Estudante de computação.",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["nome"] == "Nome Novo"
    assert body["curso"] == {"id": str(course_id), "nome": "Ciência da Computação"}
    assert body["semestre"] == 4
    assert body["bio"] == "Estudante de computação."

    read = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(token))
    assert read.json() == body


async def test_update_does_not_change_email_password_or_permissions(
    perfil_client: AsyncClient,
) -> None:
    email = "identidade@example.com"
    token = await register(perfil_client, email, "Identidade Fixa")
    user_id = await user_id_for(perfil_client, email)
    async with perfil_client.session_factory() as session:
        before = await session.scalar(select(User).where(User.id == user_id))
        assert before is not None
        hashed_password = before.hashed_password

    rejected = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"email": "outro@example.com"},
    )
    assert rejected.status_code == 422

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"nome": "Identidade Renomeada"},
    )
    assert response.status_code == 200, response.text

    async with perfil_client.session_factory() as session:
        after = await session.scalar(select(User).where(User.id == user_id))
        assert after is not None
        assert after.email == email
        assert after.hashed_password == hashed_password
        assert after.is_superuser is False

    login = await perfil_client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200


async def test_profiles_are_isolated_between_users(perfil_client: AsyncClient) -> None:
    course_id = await create_course(perfil_client, "Design Digital")
    alice = await register(perfil_client, "alice@example.com", "Alice")
    bob = await register(perfil_client, "bob@example.com", "Bob")

    updated = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(alice),
        json={"nome": "Alice Editada", "curso_id": str(course_id), "semestre": 2},
    )
    assert updated.status_code == 200, updated.text

    bob_profile = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(bob))
    assert bob_profile.status_code == 200
    assert bob_profile.json()["nome"] == "Bob"
    assert bob_profile.json()["curso"] is None
    assert bob_profile.json()["semestre"] is None

    alice_profile = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(alice))
    assert alice_profile.json()["nome"] == "Alice Editada"
    assert alice_profile.json()["curso"]["id"] == str(course_id)


async def test_rejects_unknown_course(perfil_client: AsyncClient) -> None:
    token = await register(perfil_client, "curso-inexistente@example.com", "Curso Inválido")

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"curso_id": str(uuid.uuid4())},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert "curso" in body["error"].lower()

    profile = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(token))
    assert profile.json()["curso"] is None


async def test_rejects_course_not_approved(perfil_client: AsyncClient) -> None:
    course_id = await create_course(perfil_client, "Curso Em Análise", CatalogStatus.PENDING)
    token = await register(perfil_client, "curso-pendente@example.com", "Curso Pendente")

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"curso_id": str(course_id)},
    )

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"

    profile = await perfil_client.get("/api/v1/usuarios/me/perfil", headers=auth(token))
    assert profile.json()["curso"] is None


@pytest.mark.parametrize("semestre", [0, 13, -1])
async def test_rejects_semester_out_of_range(perfil_client: AsyncClient, semestre: int) -> None:
    token = await register(perfil_client, f"semestre-{semestre}@example.com", "Semestre")

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"semestre": semestre},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert "semestre" in body["error"].lower()


async def test_rejects_bio_longer_than_limit(perfil_client: AsyncClient) -> None:
    token = await register(perfil_client, "bio-longa@example.com", "Bio Longa")

    response = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"bio": "a" * 501},
    )

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert "bio" in body["error"].lower()


async def test_rejects_empty_name_and_clears_optional_fields(
    perfil_client: AsyncClient,
) -> None:
    course_id = await create_course(perfil_client, "Sistemas de Informação")
    token = await register(perfil_client, "limpa@example.com", "Limpa Campos")
    await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"curso_id": str(course_id), "semestre": 3, "bio": "Bio inicial."},
    )

    empty_name = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"nome": None},
    )
    assert empty_name.status_code == 422
    assert empty_name.json()["code"] == "validation_error"

    cleared = await perfil_client.patch(
        "/api/v1/usuarios/me/perfil",
        headers=auth(token),
        json={"curso_id": None, "semestre": None, "bio": None},
    )
    assert cleared.status_code == 200, cleared.text
    body = cleared.json()
    assert body["curso"] is None
    assert body["semestre"] is None
    assert body["bio"] is None
    assert body["nome"] == "Limpa Campos"
