import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.social.models import Comment, Post, PostBookmark, PostLike
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def post_client():
    limiter.reset()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="testing",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        JWT_SECRET="test-jwt-secret-key-minimum-32-chars-long!",
    )
    app = create_app()
    engine = create_async_engine(settings.async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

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


async def create_board(client: AsyncClient, token: str, title: str = "Projeto") -> dict:
    response = await client.post(
        "/api/v1/boards",
        headers=auth(token),
        json={"title": title, "description": "Projeto de teste"},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_post(
    client: AsyncClient, token: str, content: str = "Olá mundo", project_id: str | None = None
):
    payload: dict[str, str] = {"content": content}
    if project_id is not None:
        payload["project_id"] = project_id
    return await client.post("/api/v1/posts", headers=auth(token), json=payload)


class TestCreate:
    async def test_publica_texto(self, post_client):
        token = await register(post_client, "autor@example.com")
        author_id = await user_id_for(post_client, "autor@example.com")

        response = await create_post(post_client, token, "  Olá   mundo  ")

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["content"] == "Olá mundo"
        assert body["author_type"] == "user"
        assert body["post_type"] == "status"
        assert body["author"] == {
            "id": author_id,
            "nome": "autor",
            "email": "autor@example.com",
        }
        assert body["project_id"] is None
        assert body["project"] is None
        assert body["likes_count"] == 0
        assert body["comments_count"] == 0
        assert body["liked"] is False
        assert body["saved"] is False
        assert body["is_edited"] is False

    async def test_publica_com_projeto(self, post_client):
        token = await register(post_client, "autor@example.com")
        board = await create_board(post_client, token, "Projeto Alfa")

        response = await create_post(post_client, token, "No projeto", board["id"])

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["project_id"] == board["id"]
        assert body["project"] == {"id": board["id"], "title": "Projeto Alfa"}

    async def test_projeto_inexistente_retorna_404(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "x", str(uuid.uuid4()))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_texto_vazio_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "")

        assert response.status_code == 422

    async def test_texto_apenas_espacos_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "   \n\t  ")

        assert response.status_code == 422

    async def test_texto_longo_demais_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "a" * 5001)

        assert response.status_code == 422

    async def test_texto_nao_string_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post(
            "/api/v1/posts", headers=auth(token), json={"content": 123}
        )

        assert response.status_code == 422

    async def test_campo_extra_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post(
            "/api/v1/posts",
            headers=auth(token),
            json={"content": "x", "post_type": "task"},
        )

        assert response.status_code == 422

    async def test_criar_exige_autenticacao(self, post_client):
        response = await post_client.post("/api/v1/posts", json={"content": "x"})

        assert response.status_code == 401


class TestList:
    async def test_lista_vazia(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.get("/api/v1/posts", headers=auth(token))

        assert response.status_code == 200
        assert response.json() == []

    async def test_lista_mais_recente_primeiro(self, post_client):
        token = await register(post_client, "autor@example.com")
        first = (await create_post(post_client, token, "primeiro")).json()
        second = (await create_post(post_client, token, "segundo")).json()

        response = await post_client.get("/api/v1/posts", headers=auth(token))

        assert response.status_code == 200
        assert [post["id"] for post in response.json()] == [second["id"], first["id"]]

    async def test_lista_com_contagens_e_flags(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        other_id = await user_id_for(post_client, "other@example.com")
        post = (await create_post(post_client, owner, "conteúdo")).json()

        async with post_client.session_factory() as session:
            session.add(PostLike(post_id=uuid.UUID(post["id"]), user_id=uuid.UUID(other_id)))
            session.add(PostBookmark(post_id=uuid.UUID(post["id"]), user_id=uuid.UUID(other_id)))
            session.add(
                Comment(
                    post_id=uuid.UUID(post["id"]),
                    author_id=uuid.UUID(other_id),
                    content="oi",
                )
            )
            await session.commit()

        response = await post_client.get("/api/v1/posts", headers=auth(other))

        body = response.json()
        assert len(body) == 1
        assert body[0]["likes_count"] == 1
        assert body[0]["comments_count"] == 1
        assert body[0]["liked"] is True
        assert body[0]["saved"] is True

    async def test_lista_filtra_por_tipo(self, post_client):
        token = await register(post_client, "autor@example.com")
        author_id = await user_id_for(post_client, "autor@example.com")
        await create_post(post_client, token, "manual")

        async with post_client.session_factory() as session:
            session.add(
                Post(
                    user_id=uuid.UUID(author_id),
                    author_type="system",
                    post_type="task",
                    content="task concluída",
                    event_type="task",
                    event_id=uuid.uuid4(),
                )
            )
            await session.commit()

        response = await post_client.get("/api/v1/posts?post_type=task", headers=auth(token))

        body = response.json()
        assert len(body) == 1
        assert body[0]["post_type"] == "task"

    async def test_lista_filtra_por_projeto(self, post_client):
        token = await register(post_client, "autor@example.com")
        board = await create_board(post_client, token, "Projeto Alfa")
        await create_post(post_client, token, "com projeto", board["id"])
        await create_post(post_client, token, "sem projeto")

        response = await post_client.get(
            f"/api/v1/posts?project_id={board['id']}", headers=auth(token)
        )

        body = response.json()
        assert len(body) == 1
        assert body[0]["project_id"] == board["id"]

    async def test_lista_paginada(self, post_client):
        token = await register(post_client, "autor@example.com")
        for index in range(3):
            await create_post(post_client, token, f"post {index}")

        response = await post_client.get("/api/v1/posts?limit=1&offset=1", headers=auth(token))

        assert response.status_code == 200
        assert len(response.json()) == 1

    async def test_tipo_invalido_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.get("/api/v1/posts?post_type=invalido", headers=auth(token))

        assert response.status_code == 422

    async def test_listar_exige_autenticacao(self, post_client):
        response = await post_client.get("/api/v1/posts")

        assert response.status_code == 401


class TestDelete:
    async def test_exclui_propria_publicacao(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "x")).json()

        response = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token))

        assert response.status_code == 204
        listing = (await post_client.get("/api/v1/posts", headers=auth(token))).json()
        assert listing == []

    async def test_nao_exclui_publicacao_de_outro(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        post = (await create_post(post_client, owner, "x")).json()

        response = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(other))

        assert response.status_code == 403

    async def test_nao_exclui_publicacao_automatica(self, post_client):
        token = await register(post_client, "autor@example.com")
        author_id = await user_id_for(post_client, "autor@example.com")

        async with post_client.session_factory() as session:
            post = Post(
                user_id=uuid.UUID(author_id),
                author_type="system",
                post_type="task",
                content="automática",
                event_type="task",
                event_id=uuid.uuid4(),
            )
            session.add(post)
            await session.commit()
            post_id = str(post.id)

        response = await post_client.delete(f"/api/v1/posts/{post_id}", headers=auth(token))

        assert response.status_code == 403

    async def test_publicacao_inexistente_retorna_404(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}", headers=auth(token))

        assert response.status_code == 404

    async def test_excluir_exige_autenticacao(self, post_client):
        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}")

        assert response.status_code == 401
