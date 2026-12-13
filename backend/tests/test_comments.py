import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.social.models import CommentLike
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def comment_client():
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


async def create_post(client: AsyncClient, token: str, content: str = "Publicação") -> dict:
    response = await client.post("/api/v1/posts", headers=auth(token), json={"content": content})
    assert response.status_code == 201, response.text
    return response.json()


async def create_comment(
    client: AsyncClient,
    token: str,
    post_id: str,
    content: str = "Comentário",
):
    return await client.post(
        f"/api/v1/posts/{post_id}/comments",
        headers=auth(token),
        json={"content": content},
    )


async def reply_to_comment(
    client: AsyncClient,
    token: str,
    post_id: str,
    comment_id: str,
    content: str = "Resposta",
):
    return await client.post(
        f"/api/v1/posts/{post_id}/comments/{comment_id}/reply",
        headers=auth(token),
        json={"content": content},
    )


class TestCreateComment:
    async def test_cria_comentario_de_topo(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        author_id = await user_id_for(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await create_comment(comment_client, token, post["id"], "  Olá   mundo  ")

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["content"] == "Olá mundo"
        assert body["post_id"] == post["id"]
        assert body["parent_id"] is None
        assert body["author"] == {
            "id": author_id,
            "nome": "autor",
            "email": "autor@example.com",
            "imagem": None,
        }
        assert body["likes_count"] == 0
        assert body["liked"] is False
        assert body["is_own"] is True
        assert body["replies"] == []
        assert body["created_at"]

    async def test_conteudo_vazio_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await create_comment(comment_client, token, post["id"], "")

        assert response.status_code == 422

    async def test_conteudo_apenas_espacos_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await create_comment(comment_client, token, post["id"], "   \n\t  ")

        assert response.status_code == 422

    async def test_conteudo_longo_demais_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await create_comment(comment_client, token, post["id"], "a" * 2001)

        assert response.status_code == 422

    async def test_conteudo_nao_string_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await comment_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(token),
            json={"content": 123},
        )

        assert response.status_code == 422

    async def test_campo_extra_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await comment_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(token),
            json={"content": "x", "parent_id": str(uuid.uuid4())},
        )

        assert response.status_code == 422

    async def test_post_inexistente_retorna_404(self, comment_client):
        token = await register(comment_client, "autor@example.com")

        response = await create_comment(comment_client, token, str(uuid.uuid4()))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_criar_exige_autenticacao(self, comment_client):
        response = await comment_client.post(
            f"/api/v1/posts/{uuid.uuid4()}/comments",
            json={"content": "x"},
        )

        assert response.status_code == 401


class TestCreateReply:
    async def test_responde_comentario_de_topo(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"], "topo")).json()

        response = await reply_to_comment(
            comment_client, token, post["id"], comment["id"], "  Uma   resposta  "
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["content"] == "Uma resposta"
        assert body["post_id"] == post["id"]
        assert body["parent_id"] == comment["id"]
        assert body["is_own"] is True
        assert body["replies"] == []

    async def test_nao_responde_a_uma_resposta(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()
        reply = (await reply_to_comment(comment_client, token, post["id"], comment["id"])).json()

        response = await reply_to_comment(comment_client, token, post["id"], reply["id"])

        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"

    async def test_nao_responde_comentario_de_outra_publicacao(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        first_post = await create_post(comment_client, token, "Primeira")
        second_post = await create_post(comment_client, token, "Segunda")
        comment = (await create_comment(comment_client, token, first_post["id"])).json()

        response = await reply_to_comment(comment_client, token, second_post["id"], comment["id"])

        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"

    async def test_comentario_inexistente_retorna_404(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await reply_to_comment(comment_client, token, post["id"], str(uuid.uuid4()))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_post_inexistente_retorna_404(self, comment_client):
        token = await register(comment_client, "autor@example.com")

        response = await reply_to_comment(
            comment_client, token, str(uuid.uuid4()), str(uuid.uuid4())
        )

        assert response.status_code == 404

    async def test_resposta_conteudo_vazio_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()

        response = await reply_to_comment(comment_client, token, post["id"], comment["id"], "")

        assert response.status_code == 422

    async def test_responder_exige_autenticacao(self, comment_client):
        response = await comment_client.post(
            f"/api/v1/posts/{uuid.uuid4()}/comments/{uuid.uuid4()}/reply",
            json={"content": "x"},
        )

        assert response.status_code == 401


class TestListComments:
    async def test_lista_vazia(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(token)
        )

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    async def test_lista_mais_recente_primeiro(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        first = (await create_comment(comment_client, token, post["id"], "primeiro")).json()
        second = (await create_comment(comment_client, token, post["id"], "segundo")).json()

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(token)
        )

        assert response.status_code == 200
        ids = [item["id"] for item in response.json()["items"]]
        assert ids == [second["id"], first["id"]]

    async def test_respostas_aninhadas_em_ordem_cronologica(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"], "topo")).json()
        first_reply = (
            await reply_to_comment(comment_client, token, post["id"], comment["id"], "primeira")
        ).json()
        second_reply = (
            await reply_to_comment(comment_client, token, post["id"], comment["id"], "segunda")
        ).json()

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(token)
        )

        items = response.json()["items"]
        assert [item["id"] for item in items] == [comment["id"]]
        replies = items[0]["replies"]
        assert [reply["id"] for reply in replies] == [first_reply["id"], second_reply["id"]]
        assert all(reply["parent_id"] == comment["id"] for reply in replies)
        assert all(reply["replies"] == [] for reply in replies)

    async def test_comentarios_proprios_e_de_outros_na_listagem(self, comment_client):
        owner = await register(comment_client, "owner@example.com")
        other = await register(comment_client, "other@example.com")
        post = await create_post(comment_client, owner)
        own_comment = (await create_comment(comment_client, owner, post["id"], "meu")).json()
        other_comment = (await create_comment(comment_client, other, post["id"], "de outro")).json()

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(owner)
        )

        assert response.status_code == 200
        by_id = {item["id"]: item for item in response.json()["items"]}
        assert by_id[own_comment["id"]]["is_own"] is True
        assert by_id[other_comment["id"]]["is_own"] is False
        assert by_id[other_comment["id"]]["author"] == {
            "id": await user_id_for(comment_client, "other@example.com"),
            "nome": "other",
            "email": "other@example.com",
            "imagem": None,
        }

    async def test_respostas_proprias_e_de_outros_na_listagem_aninhada(self, comment_client):
        owner = await register(comment_client, "owner@example.com")
        other = await register(comment_client, "other@example.com")
        post = await create_post(comment_client, owner)
        comment = (await create_comment(comment_client, owner, post["id"], "topo")).json()
        own_reply = (
            await reply_to_comment(comment_client, owner, post["id"], comment["id"], "minha")
        ).json()
        other_reply = (
            await reply_to_comment(comment_client, other, post["id"], comment["id"], "de outro")
        ).json()

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(owner)
        )

        assert response.status_code == 200
        replies = response.json()["items"][0]["replies"]
        by_id = {reply["id"]: reply for reply in replies}
        assert by_id[own_reply["id"]]["is_own"] is True
        assert by_id[other_reply["id"]]["is_own"] is False

    async def test_pagina_por_cursor_cobre_todos_sem_duplicados(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        created = [
            (await create_comment(comment_client, token, post["id"], f"comentário {index}")).json()
            for index in range(3)
        ]

        first = (
            await comment_client.get(
                f"/api/v1/posts/{post['id']}/comments?limit=2", headers=auth(token)
            )
        ).json()
        assert len(first["items"]) == 2
        assert first["has_more"] is True
        assert first["next_cursor"] is not None

        second = (
            await comment_client.get(
                f"/api/v1/posts/{post['id']}/comments?limit=2&cursor={first['next_cursor']}",
                headers=auth(token),
            )
        ).json()
        assert len(second["items"]) == 1
        assert second["has_more"] is False
        assert second["next_cursor"] is None

        seen = [item["id"] for item in first["items"] + second["items"]]
        assert len(seen) == len(set(seen))
        assert set(seen) == {comment["id"] for comment in created}

    async def test_cursor_invalido_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments?cursor=invalido", headers=auth(token)
        )

        assert response.status_code == 422

    async def test_limit_invalido_retorna_422(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)

        response = await comment_client.get(
            f"/api/v1/posts/{post['id']}/comments?limit=0", headers=auth(token)
        )

        assert response.status_code == 422

    async def test_post_inexistente_retorna_404(self, comment_client):
        token = await register(comment_client, "autor@example.com")

        response = await comment_client.get(
            f"/api/v1/posts/{uuid.uuid4()}/comments", headers=auth(token)
        )

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_listar_exige_autenticacao(self, comment_client):
        response = await comment_client.get(f"/api/v1/posts/{uuid.uuid4()}/comments")

        assert response.status_code == 401


class TestCommentLike:
    async def test_curtir_comentario_persiste_e_retorna_estado(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()

        response = await comment_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["likes_count"] == 1
        assert body["liked"] is True
        assert body["is_own"] is True
        assert body["replies"] == []

    async def test_curtir_repetido_nao_duplica(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()

        first = await comment_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )
        second = await comment_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert first.status_code == 200, first.text
        assert second.status_code == 200, second.text
        assert second.json()["likes_count"] == 1
        async with comment_client.session_factory() as session:
            total = await session.scalar(
                select(func.count())
                .select_from(CommentLike)
                .where(CommentLike.comment_id == uuid.UUID(comment["id"]))
            )
        assert total == 1

    async def test_descurtir_remove(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()
        await comment_client.post(f"/api/v1/comments/{comment['id']}/like", headers=auth(token))

        response = await comment_client.delete(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["likes_count"] == 0
        assert body["liked"] is False

    async def test_descurtir_sem_curtida_e_idempotente(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()

        response = await comment_client.delete(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        assert response.json()["liked"] is False

    async def test_curtida_de_outro_usuario_conta_sem_marcar_atual(self, comment_client):
        owner = await register(comment_client, "owner@example.com")
        other = await register(comment_client, "other@example.com")
        post = await create_post(comment_client, owner)
        comment = (await create_comment(comment_client, owner, post["id"])).json()
        await comment_client.post(f"/api/v1/comments/{comment['id']}/like", headers=auth(other))

        listing = (
            await comment_client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(owner))
        ).json()

        assert listing["items"][0]["likes_count"] == 1
        assert listing["items"][0]["liked"] is False

    async def test_likes_refletidos_em_list_comments(self, comment_client):
        token = await register(comment_client, "autor@example.com")
        post = await create_post(comment_client, token)
        comment = (await create_comment(comment_client, token, post["id"])).json()
        reply = (await reply_to_comment(comment_client, token, post["id"], comment["id"])).json()
        await comment_client.post(f"/api/v1/comments/{comment['id']}/like", headers=auth(token))
        await comment_client.post(f"/api/v1/comments/{reply['id']}/like", headers=auth(token))

        listing = (
            await comment_client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(token))
        ).json()

        assert listing["items"][0]["likes_count"] == 1
        assert listing["items"][0]["liked"] is True
        assert listing["items"][0]["replies"][0]["likes_count"] == 1
        assert listing["items"][0]["replies"][0]["liked"] is True

    async def test_curtir_comentario_de_outro_nao_marca_como_proprio(self, comment_client):
        owner = await register(comment_client, "owner@example.com")
        other = await register(comment_client, "other@example.com")
        post = await create_post(comment_client, owner)
        comment = (await create_comment(comment_client, owner, post["id"])).json()

        response = await comment_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(other)
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["liked"] is True
        assert body["is_own"] is False

    async def test_curtir_comentario_inexistente_retorna_404(self, comment_client):
        token = await register(comment_client, "autor@example.com")

        response = await comment_client.post(
            f"/api/v1/comments/{uuid.uuid4()}/like", headers=auth(token)
        )

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_curtir_exige_autenticacao(self, comment_client):
        response = await comment_client.post(f"/api/v1/comments/{uuid.uuid4()}/like")

        assert response.status_code == 401

    async def test_descurtir_exige_autenticacao(self, comment_client):
        response = await comment_client.delete(f"/api/v1/comments/{uuid.uuid4()}/like")

        assert response.status_code == 401
