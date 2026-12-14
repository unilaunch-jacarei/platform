import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import BoardMember
from backend.domains.social.models import Comment, CommentLike, Post, PostBookmark, PostLike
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
            "imagem": None,
        }
        assert body["project_id"] is None
        assert body["project"] is None
        assert body["likes_count"] == 0
        assert body["comments_count"] == 0
        assert body["liked"] is False
        assert body["saved"] is False
        assert body["is_edited"] is False
        assert body["is_own"] is True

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
        body = response.json()
        assert body["items"] == []
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    async def test_lista_mais_recente_primeiro(self, post_client):
        token = await register(post_client, "autor@example.com")
        first = (await create_post(post_client, token, "primeiro")).json()
        second = (await create_post(post_client, token, "segundo")).json()

        response = await post_client.get("/api/v1/posts", headers=auth(token))

        assert response.status_code == 200
        assert [post["id"] for post in response.json()["items"]] == [second["id"], first["id"]]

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

        body = response.json()["items"]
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

        body = response.json()["items"]
        assert len(body) == 1
        assert body[0]["post_type"] == "task"
        assert body[0]["is_own"] is False

    async def test_filtro_por_tipo_preserva_publicacao_propria(self, post_client):
        token = await register(post_client, "autor@example.com")
        await create_post(post_client, token, "manual")

        response = await post_client.get("/api/v1/posts?post_type=status", headers=auth(token))

        body = response.json()["items"]
        assert len(body) == 1
        assert body[0]["post_type"] == "status"
        assert body[0]["is_own"] is True

    async def test_publicacao_propria_na_timeline_e_minha(self, post_client):
        token = await register(post_client, "autor@example.com")
        await create_post(post_client, token, "minha publicação")

        body = (await post_client.get("/api/v1/posts", headers=auth(token))).json()["items"]

        assert len(body) == 1
        assert body[0]["is_own"] is True

    async def test_lista_filtra_por_projeto(self, post_client):
        token = await register(post_client, "autor@example.com")
        board = await create_board(post_client, token, "Projeto Alfa")
        await create_post(post_client, token, "com projeto", board["id"])
        await create_post(post_client, token, "sem projeto")

        response = await post_client.get(
            f"/api/v1/posts?project_id={board['id']}", headers=auth(token)
        )

        body = response.json()["items"]
        assert len(body) == 1
        assert body[0]["project_id"] == board["id"]

    async def test_publicacao_de_outro_usuario_nao_e_minha(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        await create_post(post_client, owner, "post do owner")

        body = (await post_client.get("/api/v1/posts", headers=auth(other))).json()["items"]

        assert len(body) == 1
        assert body[0]["is_own"] is False

    async def test_publicacao_automatica_sobre_o_usuario_autenticado_nao_e_minha(self, post_client):
        token = await register(post_client, "autor@example.com")
        author_id = await user_id_for(post_client, "autor@example.com")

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

        body = (await post_client.get("/api/v1/posts", headers=auth(token))).json()["items"]

        assert len(body) == 1
        assert body[0]["author"]["id"] == author_id
        assert body[0]["is_own"] is False

    async def test_publicacao_automatica_sobre_outra_pessoa_nao_e_minha(self, post_client):
        token = await register(post_client, "autor@example.com")
        await register(post_client, "outro@example.com")
        other_id = await user_id_for(post_client, "outro@example.com")

        async with post_client.session_factory() as session:
            session.add(
                Post(
                    user_id=uuid.UUID(other_id),
                    author_type="system",
                    post_type="badge",
                    content="badge conquistada",
                    event_type="badge",
                    event_id=uuid.uuid4(),
                )
            )
            await session.commit()

        body = (await post_client.get("/api/v1/posts", headers=auth(token))).json()["items"]

        assert len(body) == 1
        assert body[0]["is_own"] is False

    async def test_lista_tem_mais_e_cursor(self, post_client):
        token = await register(post_client, "autor@example.com")
        for index in range(3):
            await create_post(post_client, token, f"post {index}")

        response = await post_client.get("/api/v1/posts?limit=2", headers=auth(token))

        assert response.status_code == 200
        body = response.json()
        assert len(body["items"]) == 2
        assert body["has_more"] is True
        assert body["next_cursor"] is not None

    async def test_ultima_pagina_sem_mais_resultados(self, post_client):
        token = await register(post_client, "autor@example.com")
        await create_post(post_client, token, "único")

        response = await post_client.get("/api/v1/posts?limit=2", headers=auth(token))

        body = response.json()
        assert len(body["items"]) == 1
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    async def test_nova_publicacao_entre_consultas_nao_duplica(self, post_client):
        token = await register(post_client, "autor@example.com")
        for index in range(3):
            await create_post(post_client, token, f"post {index}")

        page1 = (await post_client.get("/api/v1/posts?limit=2", headers=auth(token))).json()
        assert page1["has_more"] is True
        first_page_ids = {post["id"] for post in page1["items"]}

        new_post = (await create_post(post_client, token, "novo entre consultas")).json()

        page2 = (
            await post_client.get(
                f"/api/v1/posts?limit=2&cursor={page1['next_cursor']}", headers=auth(token)
            )
        ).json()
        second_page_ids = {post["id"] for post in page2["items"]}

        assert not (first_page_ids & second_page_ids)
        assert new_post["id"] not in second_page_ids

    async def test_pagina_por_cursor_cobre_todos_sem_duplicados(self, post_client):
        token = await register(post_client, "autor@example.com")
        created = [
            (await create_post(post_client, token, f"post {index}")).json() for index in range(5)
        ]

        seen: list[str] = []
        cursor: str | None = None
        while True:
            url = "/api/v1/posts?limit=2"
            if cursor is not None:
                url += f"&cursor={cursor}"
            body = (await post_client.get(url, headers=auth(token))).json()
            seen.extend(post["id"] for post in body["items"])
            cursor = body["next_cursor"]
            if not body["has_more"]:
                break

        assert len(seen) == len(set(seen))
        assert set(seen) == {post["id"] for post in created}

    async def test_cursor_invalido_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.get("/api/v1/posts?cursor=invalido", headers=auth(token))

        assert response.status_code == 422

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
        assert listing["items"] == []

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

    async def test_exclui_publicacao_com_comentarios_e_respostas(self, post_client):
        token = await register(post_client, "autor@example.com")
        other = await register(post_client, "outro@example.com")
        post = (await create_post(post_client, token, "com interações")).json()
        comment = (
            await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(other),
                json={"content": "comentário"},
            )
        ).json()
        reply = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments/{comment['id']}/reply",
            headers=auth(other),
            json={"content": "resposta"},
        )
        await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(other))
        await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(other))
        await post_client.post(f"/api/v1/comments/{comment['id']}/like", headers=auth(other))
        await post_client.post(
            f"/api/v1/posts/{post['id']}/comments/{comment['id']}/reply",
            headers=auth(token),
            json={"content": "resposta do autor"},
        )
        assert reply.status_code == 201, reply.text

        response = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token))

        assert response.status_code == 204, response.text
        async with post_client.session_factory() as session:
            for model in (Comment, CommentLike, PostLike, PostBookmark, Post):
                total = await session.scalar(select(func.count()).select_from(model))
                assert total == 0
        assert (await post_client.get("/api/v1/posts", headers=auth(other))).json()["items"] == []

    async def test_nao_membro_nao_ve_publicacao_restrita_ao_excluir(self, post_client):
        owner = await register(post_client, "owner@example.com")
        member = await register(post_client, "member@example.com")
        stranger = await register(post_client, "stranger@example.com")
        member_id = await user_id_for(post_client, "member@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": member_id, "role": "member"},
        )
        assert added.status_code == 201, added.text
        post = (await create_post(post_client, owner, "Conteúdo restrito", board["id"])).json()

        outsider = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(stranger))
        non_author = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(member))
        assert outsider.status_code == 404
        assert non_author.status_code == 403

    async def test_publicacao_inexistente_retorna_404(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}", headers=auth(token))

        assert response.status_code == 404

    async def test_excluir_exige_autenticacao(self, post_client):
        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}")

        assert response.status_code == 401


class TestLike:
    async def test_curtir_persiste_e_retorna_estado(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "curtível")).json()

        response = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["likes_count"] == 1
        assert body["liked"] is True
        assert body["saved"] is False
        assert body["is_own"] is True

    async def test_curtir_repetido_nao_duplica(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "curtível")).json()

        first = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))
        second = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert first.status_code == 200, first.text
        assert second.status_code == 200, second.text
        assert second.json()["likes_count"] == 1
        async with post_client.session_factory() as session:
            total = await session.scalar(
                select(func.count())
                .select_from(PostLike)
                .where(PostLike.post_id == uuid.UUID(post["id"]))
            )
        assert total == 1

    async def test_descurtir_remove(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "curtível")).json()
        await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        response = await post_client.delete(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["likes_count"] == 0
        assert body["liked"] is False

    async def test_descurtir_sem_curtida_e_idempotente(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "curtível")).json()

        response = await post_client.delete(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert response.status_code == 200, response.text
        assert response.json()["liked"] is False

    async def test_curtida_de_outro_usuario_conta_sem_marcar_atual(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        post = (await create_post(post_client, owner, "curtível")).json()
        await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(other))

        listing = (await post_client.get("/api/v1/posts", headers=auth(owner))).json()

        assert listing["items"][0]["likes_count"] == 1
        assert listing["items"][0]["liked"] is False

    async def test_curtir_publicacao_inexistente_retorna_404(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post(f"/api/v1/posts/{uuid.uuid4()}/like", headers=auth(token))

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_curtir_id_invalido_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post("/api/v1/posts/nao-e-uuid/like", headers=auth(token))

        assert response.status_code == 422

    async def test_curtir_exige_autenticacao(self, post_client):
        response = await post_client.post(f"/api/v1/posts/{uuid.uuid4()}/like")

        assert response.status_code == 401

    async def test_descurtir_exige_autenticacao(self, post_client):
        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}/like")

        assert response.status_code == 401


class TestSave:
    async def test_salvar_persiste_e_retorna_estado(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "salvável")).json()

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["saved"] is True
        assert body["liked"] is False
        assert body["likes_count"] == 0
        assert body["is_own"] is True

    async def test_salvar_repetido_nao_duplica(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "salvável")).json()

        first = await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token))
        second = await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token))

        assert first.status_code == 200, first.text
        assert second.status_code == 200, second.text
        assert second.json()["saved"] is True
        async with post_client.session_factory() as session:
            total = await session.scalar(
                select(func.count())
                .select_from(PostBookmark)
                .where(PostBookmark.post_id == uuid.UUID(post["id"]))
            )
        assert total == 1

    async def test_desfazer_salvamento_remove(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "salvável")).json()
        await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token))

        response = await post_client.delete(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        assert response.json()["saved"] is False

    async def test_desfazer_salvamento_sem_salvar_e_idempotente(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "salvável")).json()

        response = await post_client.delete(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
        )

        assert response.status_code == 200, response.text
        assert response.json()["saved"] is False

    async def test_salvamento_de_outro_usuario_nao_marca_atual(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        post = (await create_post(post_client, owner, "salvável")).json()
        await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(other))

        listing = (await post_client.get("/api/v1/posts", headers=auth(owner))).json()

        assert listing["items"][0]["saved"] is False

    async def test_salvar_publicacao_inexistente_retorna_404(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post(
            f"/api/v1/posts/{uuid.uuid4()}/bookmark", headers=auth(token)
        )

        assert response.status_code == 404
        assert response.json()["code"] == "not_found"

    async def test_salvar_id_invalido_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.post("/api/v1/posts/nao-e-uuid/bookmark", headers=auth(token))

        assert response.status_code == 422

    async def test_salvar_exige_autenticacao(self, post_client):
        response = await post_client.post(f"/api/v1/posts/{uuid.uuid4()}/bookmark")

        assert response.status_code == 401

    async def test_desfazer_salvamento_exige_autenticacao(self, post_client):
        response = await post_client.delete(f"/api/v1/posts/{uuid.uuid4()}/bookmark")

        assert response.status_code == 401


class TestSavedList:
    async def test_lista_salvamentos_vazia(self, post_client):
        token = await register(post_client, "autor@example.com")
        await create_post(post_client, token, "não salvo")

        response = await post_client.get("/api/v1/posts/saved", headers=auth(token))

        assert response.status_code == 200
        body = response.json()
        assert body["items"] == []
        assert body["has_more"] is False
        assert body["next_cursor"] is None

    async def test_lista_apenas_salvamentos_do_usuario(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        owner_post = (await create_post(post_client, owner, "post do owner")).json()
        other_post = (await create_post(post_client, other, "post do other")).json()
        await post_client.post(f"/api/v1/posts/{owner_post['id']}/bookmark", headers=auth(owner))
        await post_client.post(f"/api/v1/posts/{other_post['id']}/bookmark", headers=auth(other))

        response = await post_client.get("/api/v1/posts/saved", headers=auth(owner))

        assert response.status_code == 200
        items = response.json()["items"]
        assert [item["id"] for item in items] == [owner_post["id"]]
        assert items[0]["saved"] is True
        assert items[0]["is_own"] is True

        other_items = (await post_client.get("/api/v1/posts/saved", headers=auth(other))).json()[
            "items"
        ]
        assert [item["id"] for item in other_items] == [other_post["id"]]

    async def test_lista_salvos_marca_publicacao_de_outra_pessoa_como_nao_minha(self, post_client):
        owner = await register(post_client, "owner@example.com")
        other = await register(post_client, "other@example.com")
        own_post = (await create_post(post_client, owner, "post do owner")).json()
        other_post = (await create_post(post_client, other, "post do other")).json()
        await post_client.post(f"/api/v1/posts/{own_post['id']}/bookmark", headers=auth(owner))
        await post_client.post(f"/api/v1/posts/{other_post['id']}/bookmark", headers=auth(owner))

        items = (await post_client.get("/api/v1/posts/saved", headers=auth(owner))).json()["items"]

        by_id = {item["id"]: item for item in items}
        assert by_id[own_post["id"]]["is_own"] is True
        assert by_id[other_post["id"]]["is_own"] is False

    async def test_curtir_nao_aparece_como_salvamento(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "curtido")).json()
        await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        response = await post_client.get("/api/v1/posts/saved", headers=auth(token))

        assert response.json()["items"] == []

    async def test_lista_salvamentos_pagina_por_cursor(self, post_client):
        token = await register(post_client, "autor@example.com")
        created = []
        for index in range(3):
            post = (await create_post(post_client, token, f"post {index}")).json()
            created.append(post)
            await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token))

        first = (await post_client.get("/api/v1/posts/saved?limit=2", headers=auth(token))).json()
        assert len(first["items"]) == 2
        assert first["has_more"] is True
        assert first["next_cursor"] is not None
        assert all(item["saved"] is True for item in first["items"])

        second = (
            await post_client.get(
                f"/api/v1/posts/saved?limit=2&cursor={first['next_cursor']}",
                headers=auth(token),
            )
        ).json()
        assert len(second["items"]) == 1
        assert second["has_more"] is False
        assert second["next_cursor"] is None

        seen = [item["id"] for item in first["items"] + second["items"]]
        assert len(seen) == len(set(seen))
        assert set(seen) == {post["id"] for post in created}

    async def test_cursor_invalido_retorna_422(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await post_client.get("/api/v1/posts/saved?cursor=invalido", headers=auth(token))

        assert response.status_code == 422

    async def test_listar_salvamentos_exige_autenticacao(self, post_client):
        response = await post_client.get("/api/v1/posts/saved")

        assert response.status_code == 401


class TestVisibility:
    async def test_publicacao_de_projeto_visivel_apenas_para_membros(self, post_client):
        owner = await register(post_client, "owner@example.com")
        member = await register(post_client, "member@example.com")
        stranger = await register(post_client, "stranger@example.com")
        member_id = await user_id_for(post_client, "member@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")

        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": member_id, "role": "member"},
        )
        assert added.status_code == 201, added.text

        project_post = (
            await create_post(post_client, owner, "Só para o projeto", board["id"])
        ).json()
        global_post = (await create_post(post_client, owner, "Publicação global")).json()

        owner_items = (await post_client.get("/api/v1/posts", headers=auth(owner))).json()
        member_items = (await post_client.get("/api/v1/posts", headers=auth(member))).json()
        stranger_items = (await post_client.get("/api/v1/posts", headers=auth(stranger))).json()

        expected = {project_post["id"], global_post["id"]}
        assert {item["id"] for item in owner_items["items"]} == expected
        assert {item["id"] for item in member_items["items"]} == expected
        assert {item["id"] for item in stranger_items["items"]} == {global_post["id"]}

    async def test_superusuario_ve_publicacoes_de_projetos_restritos(self, post_client):
        owner = await register(post_client, "owner@example.com")
        stranger = await register(post_client, "stranger@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        project_post = (
            await create_post(post_client, owner, "Conteúdo restrito", board["id"])
        ).json()

        async with post_client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == "stranger@example.com"))
            assert user is not None
            user.is_superuser = True
            await session.commit()

        items = (await post_client.get("/api/v1/posts", headers=auth(stranger))).json()
        assert {item["id"] for item in items["items"]} == {project_post["id"]}

    async def test_nao_membro_recebe_404_nas_acoes_da_publicacao(self, post_client):
        owner = await register(post_client, "owner@example.com")
        stranger = await register(post_client, "stranger@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        post = (await create_post(post_client, owner, "Segredo", board["id"])).json()

        like = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(stranger))
        bookmark = await post_client.post(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(stranger)
        )
        comments = await post_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(stranger)
        )
        comment = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(stranger),
            json={"content": "intruso"},
        )
        assert like.status_code == 404
        assert bookmark.status_code == 404
        assert comments.status_code == 404
        assert comment.status_code == 404

        owner_comment = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(owner),
            json={"content": "comentário do dono"},
        )
        assert owner_comment.status_code == 201, owner_comment.text
        comment_id = owner_comment.json()["id"]
        reply = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments/{comment_id}/reply",
            headers=auth(stranger),
            json={"content": "resposta intrusa"},
        )
        comment_like = await post_client.post(
            f"/api/v1/comments/{comment_id}/like", headers=auth(stranger)
        )
        assert reply.status_code == 404
        assert comment_like.status_code == 404

    async def test_membro_removido_perde_salvo_e_comentarios(self, post_client):
        owner = await register(post_client, "owner@example.com")
        member = await register(post_client, "member@example.com")
        member_id = await user_id_for(post_client, "member@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": member_id, "role": "member"},
        )
        assert added.status_code == 201, added.text
        post = (await create_post(post_client, owner, "Conteúdo restrito", board["id"])).json()

        saved = await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(member))
        commented = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(member),
            json={"content": "comentário do membro"},
        )
        assert saved.status_code == 200, saved.text
        assert commented.status_code == 201, commented.text

        removed = await post_client.delete(
            f"/api/v1/boards/{board['id']}/members/{member_id}", headers=auth(owner)
        )
        assert removed.status_code == 204, removed.text

        saved_items = (await post_client.get("/api/v1/posts/saved", headers=auth(member))).json()
        comments = await post_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(member)
        )
        like = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(member))
        assert {item["id"] for item in saved_items["items"]} == set()
        assert comments.status_code == 404
        assert like.status_code == 404

    async def test_projeto_deletado_oculta_atividade_para_todos(self, post_client):
        owner = await register(post_client, "owner@example.com")
        stranger = await register(post_client, "stranger@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        post = (await create_post(post_client, owner, "Segredo do projeto", board["id"])).json()
        liked = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(owner))
        saved = await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(owner))
        assert liked.status_code == 200
        assert saved.status_code == 200

        deleted = await post_client.delete(f"/api/v1/boards/{board['id']}", headers=auth(owner))
        assert deleted.status_code == 204, deleted.text

        owner_items = (await post_client.get("/api/v1/posts", headers=auth(owner))).json()
        stranger_items = (await post_client.get("/api/v1/posts", headers=auth(stranger))).json()
        owner_saved = (await post_client.get("/api/v1/posts/saved", headers=auth(owner))).json()
        owner_comments = await post_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(owner)
        )
        stranger_like = await post_client.post(
            f"/api/v1/posts/{post['id']}/like", headers=auth(stranger)
        )
        assert {item["id"] for item in owner_items["items"]} == set()
        assert {item["id"] for item in stranger_items["items"]} == set()
        assert {item["id"] for item in owner_saved["items"]} == set()
        assert owner_comments.status_code == 404
        assert stranger_like.status_code == 404

    async def test_membro_ainda_interage_com_publicacao_do_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        member = await register(post_client, "member@example.com")
        member_id = await user_id_for(post_client, "member@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": member_id, "role": "member"},
        )
        assert added.status_code == 201, added.text
        post = (await create_post(post_client, owner, "Conteúdo do projeto", board["id"])).json()

        like = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(member))
        comment = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(member),
            json={"content": "comentário do membro"},
        )
        comments = await post_client.get(
            f"/api/v1/posts/{post['id']}/comments", headers=auth(member)
        )
        assert like.status_code == 200, like.text
        assert comment.status_code == 201, comment.text
        assert comments.status_code == 200, comments.text

    async def test_dono_sem_vinculo_ainda_ve_atividade_do_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        owner_id = await user_id_for(post_client, "owner@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        post = (await create_post(post_client, owner, "Conteúdo do dono", board["id"])).json()

        async with post_client.session_factory() as session:
            member = await session.scalar(
                select(BoardMember).where(
                    BoardMember.board_id == uuid.UUID(board["id"]),
                    BoardMember.user_id == uuid.UUID(owner_id),
                )
            )
            assert member is not None
            await session.delete(member)
            await session.commit()

        items = (await post_client.get("/api/v1/posts", headers=auth(owner))).json()
        assert {item["id"] for item in items["items"]} == {post["id"]}


class TestCreatePermission:
    async def test_nao_membro_nao_publica_em_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        stranger = await register(post_client, "stranger@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")

        response = await create_post(post_client, stranger, "Intruso", board["id"])

        assert response.status_code == 403
        assert response.json()["error"] == "Você não é membro deste projeto"

    async def test_membro_publica_em_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        member = await register(post_client, "member@example.com")
        member_id = await user_id_for(post_client, "member@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": member_id, "role": "member"},
        )
        assert added.status_code == 201, added.text

        response = await create_post(post_client, member, "Do membro", board["id"])

        assert response.status_code == 201, response.text
        assert response.json()["project_id"] == board["id"]

    async def test_viewer_nao_publica_em_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        viewer = await register(post_client, "viewer@example.com")
        viewer_id = await user_id_for(post_client, "viewer@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")
        added = await post_client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": viewer_id, "role": "viewer"},
        )
        assert added.status_code == 201, added.text

        response = await create_post(post_client, viewer, "Do viewer", board["id"])

        assert response.status_code == 403
        assert response.json()["error"] == "Seu papel no projeto não permite publicar"

    async def test_superusuario_publica_em_projeto(self, post_client):
        owner = await register(post_client, "owner@example.com")
        admin = await register(post_client, "admin@example.com")
        board = await create_board(post_client, owner, "Projeto restrito")

        async with post_client.session_factory() as session:
            user = await session.scalar(select(User).where(User.email == "admin@example.com"))
            assert user is not None
            user.is_superuser = True
            await session.commit()

        response = await create_post(post_client, admin, "Do superusuário", board["id"])

        assert response.status_code == 201, response.text


class TestRateLimit:
    async def test_limite_de_publicacao(self, post_client):
        token = await register(post_client, "autor@example.com")
        for _ in range(5):
            response = await create_post(post_client, token, "Publicação permitida")
            assert response.status_code == 201, response.text

        response = await create_post(post_client, token, "Publicação excedente")

        assert response.status_code == 429
        assert response.json()["code"] == "rate_limit_exceeded"

    async def test_limite_de_curtida(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for _ in range(30):
            response = await post_client.post(
                f"/api/v1/posts/{post['id']}/like", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert response.status_code == 429

    async def test_limite_de_comentario(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for _ in range(20):
            response = await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(token),
                json={"content": "Comentário permitido"},
            )
            assert response.status_code == 201, response.text

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(token),
            json={"content": "Comentário excedente"},
        )

        assert response.status_code == 429


class TestContentLimits:
    async def test_publicacao_acima_do_limite(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "x" * 5001)

        assert response.status_code == 422

    async def test_publicacao_no_limite(self, post_client):
        token = await register(post_client, "autor@example.com")

        response = await create_post(post_client, token, "x" * 5000)

        assert response.status_code == 201

    async def test_comentario_acima_do_limite(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(token),
            json={"content": "x" * 2001},
        )

        assert response.status_code == 422

    async def test_comentario_no_limite(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(token),
            json={"content": "x" * 2000},
        )

        assert response.status_code == 201

    async def test_conteudo_com_marcacao_fica_intacto(self, post_client):
        token = await register(post_client, "autor@example.com")
        content = '<script>alert("xss")</script>'

        response = await create_post(post_client, token, content)

        assert response.status_code == 201
        assert response.json()["content"] == content


class TestViewerWrite:
    async def _project_with_viewer(self, client):
        owner = await register(client, "owner@example.com")
        viewer = await register(client, "viewer@example.com")
        viewer_id = await user_id_for(client, "viewer@example.com")
        board = await create_board(client, owner, "Projeto restrito")
        added = await client.post(
            f"/api/v1/boards/{board['id']}/members",
            headers=auth(owner),
            json={"user_id": viewer_id, "role": "viewer"},
        )
        assert added.status_code == 201, added.text
        post = (await create_post(client, owner, "Conteúdo do projeto", board["id"])).json()
        return owner, viewer, board, post

    async def test_viewer_le_mas_nao_curte_nem_comenta_publicacao_de_projeto(self, post_client):
        owner, viewer, _board, post = await self._project_with_viewer(post_client)
        comment = (
            await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(owner),
                json={"content": "comentário do dono"},
            )
        ).json()

        read = await post_client.get(f"/api/v1/posts/{post['id']}/comments", headers=auth(viewer))
        like = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(viewer))
        comment_response = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(viewer),
            json={"content": "comentário do viewer"},
        )
        reply = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments/{comment['id']}/reply",
            headers=auth(viewer),
            json={"content": "resposta do viewer"},
        )
        comment_like = await post_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(viewer)
        )
        save = await post_client.post(f"/api/v1/posts/{post['id']}/bookmark", headers=auth(viewer))

        assert read.status_code == 200
        assert like.status_code == 403
        assert comment_response.status_code == 403
        assert reply.status_code == 403
        assert comment_like.status_code == 403
        assert save.status_code == 200

    async def test_viewer_interage_com_publicacao_global(self, post_client):
        owner = await register(post_client, "owner@example.com")
        viewer = await register(post_client, "viewer@example.com")
        post = (await create_post(post_client, owner, "Publicação global")).json()

        like = await post_client.post(f"/api/v1/posts/{post['id']}/like", headers=auth(viewer))
        comment = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments",
            headers=auth(viewer),
            json={"content": "comentário global"},
        )

        assert like.status_code == 200
        assert comment.status_code == 201


class TestRateLimitExtras:
    async def test_limite_por_conta(self, post_client):
        token_a = await register(post_client, "a@example.com")
        token_b = await register(post_client, "b@example.com")
        for _ in range(5):
            response = await create_post(post_client, token_a, "Publicação de A")
            assert response.status_code == 201, response.text
        blocked = await create_post(post_client, token_a, "Excedente de A")
        assert blocked.status_code == 429

        other = await create_post(post_client, token_b, "Publicação de B")

        assert other.status_code == 201, other.text

    async def test_limite_de_exclusao(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for index in range(20):
            response = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token))
            assert response.status_code == (204 if index == 0 else 404), response.text

        response = await post_client.delete(f"/api/v1/posts/{post['id']}", headers=auth(token))

        assert response.status_code == 429

    async def test_limite_de_remover_curtida(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for _ in range(30):
            response = await post_client.delete(
                f"/api/v1/posts/{post['id']}/like", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.delete(f"/api/v1/posts/{post['id']}/like", headers=auth(token))

        assert response.status_code == 429

    async def test_limite_de_salvamento(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for _ in range(30):
            response = await post_client.post(
                f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
        )

        assert response.status_code == 429

    async def test_limite_de_remover_salvamento(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        for _ in range(30):
            response = await post_client.delete(
                f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.delete(
            f"/api/v1/posts/{post['id']}/bookmark", headers=auth(token)
        )

        assert response.status_code == 429

    async def test_limite_de_resposta(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        comment = (
            await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(token),
                json={"content": "comentário"},
            )
        ).json()
        for _ in range(20):
            response = await post_client.post(
                f"/api/v1/posts/{post['id']}/comments/{comment['id']}/reply",
                headers=auth(token),
                json={"content": "resposta permitida"},
            )
            assert response.status_code == 201, response.text

        response = await post_client.post(
            f"/api/v1/posts/{post['id']}/comments/{comment['id']}/reply",
            headers=auth(token),
            json={"content": "resposta excedente"},
        )

        assert response.status_code == 429

    async def test_limite_de_curtida_de_comentario(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        comment = (
            await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(token),
                json={"content": "comentário"},
            )
        ).json()
        for _ in range(30):
            response = await post_client.post(
                f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.post(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert response.status_code == 429

    async def test_limite_de_remover_curtida_de_comentario(self, post_client):
        token = await register(post_client, "autor@example.com")
        post = (await create_post(post_client, token, "Publicação")).json()
        comment = (
            await post_client.post(
                f"/api/v1/posts/{post['id']}/comments",
                headers=auth(token),
                json={"content": "comentário"},
            )
        ).json()
        for _ in range(30):
            response = await post_client.delete(
                f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
            )
            assert response.status_code == 200, response.text

        response = await post_client.delete(
            f"/api/v1/comments/{comment['id']}/like", headers=auth(token)
        )

        assert response.status_code == 429
