import uuid

import pytest_asyncio
from fastapi_users.jwt import generate_jwt
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.loja.manager import loja_manager
from backend.domains.loja.models import Cosmetico, UsuarioCosmetico, UsuarioEquipamento
from backend.domains.social.models import SocialComment, SocialLike, SocialSave
from backend.domains.usuarios.auth import get_jwt_strategy
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "RegularUserPassword123!"


@pytest_asyncio.fixture
async def api_client():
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


async def register(
    client: AsyncClient,
    email: str,
    *,
    superuser: bool = False,
    papel_conta: str | None = None,
) -> tuple[str, str]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "nome": email.split("@")[0].title()},
    )
    assert response.status_code == 201, response.text
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        if superuser:
            user.is_superuser = True
        if papel_conta is not None:
            user.papel_conta = papel_conta
        await session.commit()
        user_id = str(user.id)
    login = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": PASSWORD},
    )
    assert login.status_code == 200, login.text
    return login.json()["access_token"], user_id


async def create_board(client: AsyncClient, token: str, title: str) -> dict:
    response = await client.post("/api/v1/boards", json={"title": title}, headers=auth(token))
    assert response.status_code == 201, response.text
    return response.json()


async def add_member(
    client: AsyncClient,
    owner_token: str,
    board_id: str,
    user_id: str,
    role: str = "member",
) -> None:
    response = await client.post(
        f"/api/v1/boards/{board_id}/members",
        json={"user_id": user_id, "role": role},
        headers=auth(owner_token),
    )
    assert response.status_code == 201, response.text


async def create_post(
    client: AsyncClient,
    token: str,
    content: str,
    board_id: str | None = None,
):
    body: dict[str, object] = {"content": content}
    if board_id is not None:
        body["board_id"] = board_id
    return await client.post("/api/v1/social/posts", json=body, headers=auth(token))


async def seed_equipped_cosmetic(client: AsyncClient, user_id: str) -> str:
    cosmetico = Cosmetico(
        slug="neon-violeta",
        nome="Neon Violeta",
        descricao="Contorno violeta",
        categoria="moldura",
        raridade="comum",
        preco_creditos=50,
        token_key="neon-violeta",
    )
    async with client.session_factory() as session:
        session.add(cosmetico)
        await session.flush()
        session.add(
            UsuarioCosmetico(user_id=uuid.UUID(user_id), cosmetico_id=cosmetico.id)
        )
        session.add(
            UsuarioEquipamento(
                user_id=uuid.UUID(user_id),
                categoria="moldura",
                cosmetico_id=cosmetico.id,
            )
        )
        await session.commit()
        return cosmetico.token_key


class TestSocialAuth:
    async def test_social_exige_autenticacao(self, api_client):
        post_id = uuid.uuid4()
        comment_id = uuid.uuid4()
        assert (await api_client.get("/api/v1/social/posts")).status_code == 401
        assert (await api_client.get("/api/v1/social/posts/history")).status_code == 401
        assert (
            await api_client.post("/api/v1/social/posts", json={"content": "oi"})
        ).status_code == 401
        assert (
            await api_client.delete(f"/api/v1/social/posts/{post_id}")
        ).status_code == 401
        assert (
            await api_client.post(f"/api/v1/social/posts/{post_id}/like")
        ).status_code == 401
        assert (
            await api_client.delete(f"/api/v1/social/posts/{post_id}/like")
        ).status_code == 401
        assert (
            await api_client.post(f"/api/v1/social/posts/{post_id}/save")
        ).status_code == 401
        assert (
            await api_client.delete(f"/api/v1/social/posts/{post_id}/save")
        ).status_code == 401
        assert (
            await api_client.get(f"/api/v1/social/posts/{post_id}/comments")
        ).status_code == 401
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments", json={"content": "oi"}
            )
        ).status_code == 401
        assert (
            await api_client.delete(f"/api/v1/social/comments/{comment_id}")
        ).status_code == 401


class TestSocialPosts:
    async def test_publicacao_livre_visivel_para_todos_e_sem_email(self, api_client):
        ana_token, ana_id = await register(api_client, "ana@example.com", papel_conta="gerente")
        beto_token, _ = await register(api_client, "beto@example.com")

        created = await create_post(api_client, ana_token, "  Olá\r\ncomunidade  ")
        assert created.status_code == 201, created.text
        post = created.json()
        assert post["content"] == "Olá\ncomunidade"
        assert post["board"] is None
        assert post["author"]["id"] == ana_id
        assert post["author"]["nome"] == "Ana"
        assert post["author"]["papel_conta"] == "gerente"
        assert "email" not in post["author"]
        assert set(post["author"]["cosmeticos_equipados"]) == {
            "moldura",
            "capa",
            "efeito",
            "titulo",
        }
        assert post["likes_count"] == 0
        assert post["saves_count"] == 0
        assert post["comments_count"] == 0
        assert post["liked"] is False
        assert post["saved"] is False
        assert post["can_delete"] is True
        assert "ana@example.com" not in created.text

        feed = await api_client.get("/api/v1/social/posts", headers=auth(beto_token))
        assert feed.status_code == 200, feed.text
        assert "ana@example.com" not in feed.text
        items = feed.json()["items"]
        assert len(items) == 1
        assert items[0]["id"] == post["id"]
        assert items[0]["can_delete"] is False
        assert "email" not in items[0]["author"]

        publicacoes = await api_client.get(
            "/api/v1/social/posts?filtro=publicacoes", headers=auth(beto_token)
        )
        assert [item["id"] for item in publicacoes.json()["items"]] == [post["id"]]

        salvos = await api_client.get(
            "/api/v1/social/posts?filtro=salvos", headers=auth(beto_token)
        )
        assert salvos.json()["items"] == []
        seguindo = await api_client.get(
            "/api/v1/social/posts?filtro=seguindo", headers=auth(beto_token)
        )
        assert seguindo.json()["items"] == []

    async def test_link_resolve_publicacao_antiga_e_respeita_acesso_atual_ao_projeto(
        self, api_client
    ):
        owner_token, owner_id = await register(api_client, "owner@example.com")
        member_token, member_id = await register(api_client, "member@example.com")
        outsider_token, _ = await register(api_client, "outsider@example.com")
        board_id = (await create_board(api_client, owner_token, "Projeto Restrito"))["id"]
        await add_member(api_client, owner_token, board_id, member_id)

        created = await create_post(api_client, owner_token, "Atualização antiga", board_id)
        assert created.status_code == 201, created.text
        post_id = created.json()["id"]
        path = f"/api/v1/social/posts/{post_id}"
        for index in range(51):
            newer = await create_post(api_client, outsider_token, f"Novidade {index}")
            assert newer.status_code == 201, newer.text

        feed = await api_client.get(
            "/api/v1/social/posts?filtro=publicacoes&limit=50", headers=auth(member_token)
        )
        assert feed.status_code == 200, feed.text
        assert len(feed.json()["items"]) == 50
        assert post_id not in {item["id"] for item in feed.json()["items"]}

        owner_view = await api_client.get(path, headers=auth(owner_token))
        assert owner_view.status_code == 200, owner_view.text
        assert owner_view.headers["Cache-Control"] == "private, no-store"
        assert owner_view.json() == created.json()
        assert owner_view.json()["author"]["id"] == owner_id

        liked = await api_client.post(f"{path}/like", headers=auth(member_token))
        assert liked.status_code == 200, liked.text
        member_view = await api_client.get(path, headers=auth(member_token))
        assert member_view.status_code == 200, member_view.text
        assert member_view.json()["content"] == "Atualização antiga"
        assert member_view.json()["board"] == {"id": board_id, "title": "Projeto Restrito"}
        assert member_view.json()["liked"] is True
        assert member_view.json()["can_delete"] is False

        missing = await api_client.get(
            f"/api/v1/social/posts/{uuid.uuid4()}", headers=auth(outsider_token)
        )
        assert missing.status_code == 404, missing.text
        denied = await api_client.get(path, headers=auth(outsider_token))
        assert denied.status_code == 404, denied.text
        assert denied.json() == missing.json()

        invalid = await api_client.get("/api/v1/social/posts/invalido", headers=auth(owner_token))
        assert invalid.status_code == 422, invalid.text
        strategy = get_jwt_strategy()
        expired_token = generate_jwt(
            {"sub": owner_id, "aud": strategy.token_audience},
            strategy.secret,
            lifetime_seconds=-60,
        )
        assert (await api_client.get(path, headers=auth(expired_token))).status_code == 401

        removed = await api_client.delete(
            f"/api/v1/boards/{board_id}/members/{member_id}", headers=auth(owner_token)
        )
        assert removed.status_code == 204, removed.text
        revoked = await api_client.get(path, headers=auth(member_token))
        assert revoked.status_code == 404, revoked.text
        assert revoked.json() == missing.json()

        deleted = await api_client.delete(path, headers=auth(owner_token))
        assert deleted.status_code == 204, deleted.text
        gone = await api_client.get(path, headers=auth(owner_token))
        assert gone.status_code == 404, gone.text
        assert gone.json() == missing.json()

    async def test_valida_conteudo_tamanho_e_vinculo_com_projeto(self, api_client):
        owner_token, owner_id = await register(api_client, "owner@example.com")
        dev_token, dev_id = await register(api_client, "dev@example.com")
        outsider_token, _ = await register(api_client, "outsider@example.com")
        board = await create_board(api_client, owner_token, "Projeto Alfa")
        board_id = board["id"]
        await add_member(api_client, owner_token, board_id, dev_id)

        assert (await create_post(api_client, dev_token, "x" * 501)).status_code == 422
        assert (await create_post(api_client, dev_token, "   \n  ")).status_code == 422
        at_limit = await create_post(api_client, dev_token, "x" * 500)
        assert at_limit.status_code == 201, at_limit.text

        inexistente = await create_post(api_client, dev_token, "Oi", str(uuid.uuid4()))
        assert inexistente.status_code == 404

        sem_membro = await create_post(api_client, outsider_token, "Oi", board_id)
        assert sem_membro.status_code == 403

        do_membro = await create_post(api_client, dev_token, "Avanço no Projeto", board_id)
        assert do_membro.status_code == 201, do_membro.text
        body = do_membro.json()
        assert body["board"] == {"id": board_id, "title": "Projeto Alfa"}

        do_dono = await create_post(api_client, owner_token, "Novidades", board_id)
        assert do_dono.status_code == 201, do_dono.text

        feed_outsider = await api_client.get(
            "/api/v1/social/posts", headers=auth(outsider_token)
        )
        assert [item["id"] for item in feed_outsider.json()["items"]] == [at_limit.json()["id"]]

    async def test_visibilidade_de_projeto_para_membros_e_moderador(self, api_client):
        owner_token, owner_id = await register(api_client, "owner@example.com")
        member_token, member_id = await register(api_client, "member@example.com")
        outsider_token, _ = await register(api_client, "outsider@example.com")
        moderator_token, _ = await register(api_client, "mod@example.com", superuser=True)
        board = await create_board(api_client, owner_token, "Projeto Sigiloso")
        board_id = board["id"]
        await add_member(api_client, owner_token, board_id, member_id)

        created = await create_post(api_client, member_token, "Segredo do time", board_id)
        assert created.status_code == 201, created.text
        post_id = created.json()["id"]

        moderator_post = await create_post(
            api_client, moderator_token, "Nota do Moderador", board_id
        )
        assert moderator_post.status_code == 201, moderator_post.text

        for token, expected in (
            (owner_token, True),
            (member_token, True),
            (moderator_token, True),
            (outsider_token, False),
        ):
            feed = await api_client.get("/api/v1/social/posts", headers=auth(token))
            assert feed.status_code == 200
            ids = [item["id"] for item in feed.json()["items"]]
            assert (post_id in ids) is expected

        # Interações de quem não é Membro ficam invisíveis (404).
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/like", headers=auth(outsider_token)
            )
        ).status_code == 404
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/save", headers=auth(outsider_token)
            )
        ).status_code == 404
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments",
                json={"content": "oi"},
                headers=auth(outsider_token),
            )
        ).status_code == 404
        assert (
            await api_client.get(
                f"/api/v1/social/posts/{post_id}/comments", headers=auth(outsider_token)
            )
        ).status_code == 404
        assert (
            await api_client.delete(
                f"/api/v1/social/posts/{post_id}", headers=auth(outsider_token)
            )
        ).status_code == 404

        # Membro que não é autor não pode excluir; o Moderador pode.
        assert (
            await api_client.delete(
                f"/api/v1/social/posts/{post_id}", headers=auth(owner_token)
            )
        ).status_code == 403
        deleted = await api_client.delete(
            f"/api/v1/social/posts/{post_id}", headers=auth(moderator_token)
        )
        assert deleted.status_code == 204

    async def test_exclusao_permissoes_e_cascata(self, api_client):
        ana_token, _ = await register(api_client, "ana@example.com")
        beto_token, _ = await register(api_client, "beto@example.com")
        mod_token, _ = await register(api_client, "mod@example.com", superuser=True)

        post_id = (await create_post(api_client, ana_token, "Publicação da Ana")).json()["id"]
        comment_id = (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments",
                json={"content": "Comentário"},
                headers=auth(beto_token),
            )
        ).json()["id"]
        await api_client.post(f"/api/v1/social/posts/{post_id}/like", headers=auth(beto_token))
        await api_client.post(f"/api/v1/social/posts/{post_id}/save", headers=auth(beto_token))

        other_delete = await api_client.delete(
            f"/api/v1/social/posts/{post_id}", headers=auth(beto_token)
        )
        assert other_delete.status_code == 403

        own_delete = await api_client.delete(
            f"/api/v1/social/posts/{post_id}", headers=auth(ana_token)
        )
        assert own_delete.status_code == 204

        feed = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        assert feed.json()["items"] == []
        comments = await api_client.get(
            f"/api/v1/social/posts/{post_id}/comments", headers=auth(ana_token)
        )
        assert comments.status_code == 404

        async with api_client.session_factory() as session:
            assert await session.scalar(select(func.count(SocialLike.id))) == 0
            assert await session.scalar(select(func.count(SocialSave.id))) == 0
            assert await session.scalar(select(func.count(SocialComment.id))) == 0
            assert comment_id is not None

        second_id = (await create_post(api_client, beto_token, "Publicação do Beto")).json()["id"]
        mod_delete = await api_client.delete(
            f"/api/v1/social/posts/{second_id}", headers=auth(mod_token)
        )
        assert mod_delete.status_code == 204

    async def test_filtros_seguindo_salvos_limite_e_ordem(self, api_client):
        ana_token, ana_id = await register(api_client, "ana@example.com")
        beto_token, beto_id = await register(api_client, "beto@example.com")
        carla_token, _ = await register(api_client, "carla@example.com")
        owner_token, _ = await register(api_client, "owner@example.com")

        owner_board = await create_board(api_client, owner_token, "Projeto Fechado")
        private_post = await create_post(
            api_client, owner_token, "Post privado", owner_board["id"]
        )
        assert private_post.status_code == 201

        ana_post = (await create_post(api_client, ana_token, "Post da Ana")).json()["id"]
        beto_post = (await create_post(api_client, beto_token, "Post do Beto")).json()["id"]
        carla_post = (await create_post(api_client, carla_token, "Post da Carla")).json()["id"]

        follow = await api_client.post(
            f"/api/v1/usuarios/{beto_id}/seguir", headers=auth(ana_token)
        )
        assert follow.status_code == 200, follow.text

        # Beto publica em um Projeto do qual Ana não participa: a aba Seguindo
        # continua respeitando a visibilidade de Projetos.
        beto_board = await create_board(api_client, owner_token, "Projeto do Beto")
        await add_member(api_client, owner_token, beto_board["id"], beto_id)
        beto_private = await create_post(
            api_client, beto_token, "Post privado do Beto", beto_board["id"]
        )
        assert beto_private.status_code == 201

        seguindo = await api_client.get(
            "/api/v1/social/posts?filtro=seguindo", headers=auth(ana_token)
        )
        assert [item["id"] for item in seguindo.json()["items"]] == [beto_post]
        assert beto_private.json()["id"] not in [
            item["id"] for item in seguindo.json()["items"]
        ]

        save = await api_client.post(
            f"/api/v1/social/posts/{carla_post}/save", headers=auth(ana_token)
        )
        assert save.status_code == 200
        salvos = await api_client.get(
            "/api/v1/social/posts?filtro=salvos", headers=auth(ana_token)
        )
        assert [item["id"] for item in salvos.json()["items"]] == [carla_post]

        tudo = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        all_ids = [item["id"] for item in tudo.json()["items"]]
        assert set(all_ids) == {ana_post, beto_post, carla_post}
        assert private_post.json()["id"] not in all_ids
        assert all_ids == sorted(
            all_ids,
            key=lambda post_id: next(
                item["created_at"]
                for item in tudo.json()["items"]
                if item["id"] == post_id
            ),
            reverse=True,
        )

        limited = await api_client.get(
            "/api/v1/social/posts?limit=1", headers=auth(ana_token)
        )
        assert len(limited.json()["items"]) == 1
        assert limited.json()["items"][0]["id"] == all_ids[0]
        assert (
            await api_client.get("/api/v1/social/posts?limit=0", headers=auth(ana_token))
        ).status_code == 422
        assert (
            await api_client.get(
                "/api/v1/social/posts?filtro=invalido", headers=auth(ana_token)
            )
        ).status_code == 422

        # Ana segue Beto, mas não vê publicações de Projeto alheio mesmo se Beto for autor.
        assert seguindo.status_code == 200
        assert ana_id != beto_id

    async def test_curtir_e_salvar_idempotentes_com_flags_por_participante(self, api_client):
        ana_token, _ = await register(api_client, "ana@example.com")
        beto_token, _ = await register(api_client, "beto@example.com")
        post_id = (await create_post(api_client, ana_token, "Curtam!")).json()["id"]

        like = await api_client.post(
            f"/api/v1/social/posts/{post_id}/like", headers=auth(beto_token)
        )
        assert like.status_code == 200, like.text
        assert like.json() == {
            "post_id": post_id,
            "liked": True,
            "saved": False,
            "likes_count": 1,
            "saves_count": 0,
            "comments_count": 0,
        }
        again = await api_client.post(
            f"/api/v1/social/posts/{post_id}/like", headers=auth(beto_token)
        )
        assert again.status_code == 200
        assert again.json()["liked"] is True
        assert again.json()["likes_count"] == 1

        ana_feed = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        item = ana_feed.json()["items"][0]
        assert item["likes_count"] == 1
        assert item["liked"] is False

        beto_feed = await api_client.get("/api/v1/social/posts", headers=auth(beto_token))
        item = beto_feed.json()["items"][0]
        assert item["liked"] is True
        assert item["saved"] is False

        unlike = await api_client.delete(
            f"/api/v1/social/posts/{post_id}/like", headers=auth(beto_token)
        )
        assert unlike.status_code == 200
        assert unlike.json()["liked"] is False
        assert unlike.json()["likes_count"] == 0
        unlike_again = await api_client.delete(
            f"/api/v1/social/posts/{post_id}/like", headers=auth(beto_token)
        )
        assert unlike_again.status_code == 200
        assert unlike_again.json()["likes_count"] == 0

        save = await api_client.post(
            f"/api/v1/social/posts/{post_id}/save", headers=auth(beto_token)
        )
        assert save.status_code == 200
        assert save.json()["saved"] is True
        assert save.json()["saves_count"] == 1
        save_again = await api_client.post(
            f"/api/v1/social/posts/{post_id}/save", headers=auth(beto_token)
        )
        assert save_again.status_code == 200
        assert save_again.json()["saves_count"] == 1

        salvos = await api_client.get(
            "/api/v1/social/posts?filtro=salvos", headers=auth(beto_token)
        )
        assert [entry["id"] for entry in salvos.json()["items"]] == [post_id]
        assert salvos.json()["items"][0]["saved"] is True

        unsave = await api_client.delete(
            f"/api/v1/social/posts/{post_id}/save", headers=auth(beto_token)
        )
        assert unsave.status_code == 200
        assert unsave.json()["saved"] is False
        assert unsave.json()["saves_count"] == 0
        unsave_again = await api_client.delete(
            f"/api/v1/social/posts/{post_id}/save", headers=auth(beto_token)
        )
        assert unsave_again.status_code == 200
        assert unsave_again.json()["saves_count"] == 0
        salvos_empty = await api_client.get(
            "/api/v1/social/posts?filtro=salvos", headers=auth(beto_token)
        )
        assert salvos_empty.json()["items"] == []

    async def test_interacoes_em_publicacao_inexistente_retornam_404(self, api_client):
        token, _ = await register(api_client, "ana@example.com")
        missing = uuid.uuid4()
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{missing}/like", headers=auth(token)
            )
        ).status_code == 404
        assert (
            await api_client.delete(
                f"/api/v1/social/posts/{missing}/save", headers=auth(token)
            )
        ).status_code == 404
        assert (
            await api_client.get(
                f"/api/v1/social/posts/{missing}/comments", headers=auth(token)
            )
        ).status_code == 404
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{missing}/comments",
                json={"content": "oi"},
                headers=auth(token),
            )
        ).status_code == 404
        assert (
            await api_client.delete(
                f"/api/v1/social/posts/{missing}", headers=auth(token)
            )
        ).status_code == 404
        assert (
            await api_client.delete(
                f"/api/v1/social/comments/{uuid.uuid4()}", headers=auth(token)
            )
        ).status_code == 404


class TestSocialHistory:
    async def test_historico_encontra_publicacao_anterior_a_50_novidades(self, api_client):
        author_token, _ = await register(api_client, "ana@example.com")
        other_token, _ = await register(api_client, "beto@example.com")
        original = await create_post(api_client, author_token, "Publicação antiga da Ana")
        assert original.status_code == 201, original.text

        for index in range(51):
            post = await create_post(api_client, other_token, f"Novidade {index}")
            assert post.status_code == 201, post.text

        feed = await api_client.get(
            "/api/v1/social/posts?filtro=publicacoes&limit=50", headers=auth(author_token)
        )
        assert feed.status_code == 200, feed.text
        assert original.json()["id"] not in [post["id"] for post in feed.json()["items"]]

        history = await api_client.get("/api/v1/social/posts/history", headers=auth(author_token))
        assert history.status_code == 200, history.text
        assert history.json() == {"items": [original.json()], "total": 1, "page": 1}

    async def test_historico_pagina_e_oculta_projeto_apos_perda_de_acesso(self, api_client):
        author_token, author_id = await register(api_client, "ana@example.com")
        owner_token, _ = await register(api_client, "beto@example.com")
        board = await create_board(api_client, owner_token, "Projeto reservado")
        await add_member(api_client, owner_token, board["id"], author_id)

        first = await create_post(api_client, author_token, "Primeira publicação")
        second = await create_post(api_client, author_token, "Segunda publicação")
        private = await create_post(api_client, author_token, "Só para o time", board["id"])
        assert first.status_code == second.status_code == private.status_code == 201

        history_url = "/api/v1/social/posts/history?limit=2"

        async def page(number):
            response = await api_client.get(
                f"{history_url}&page={number}", headers=auth(author_token)
            )
            assert response.status_code == 200, response.text
            return response.json()

        assert await page(1) == {"items": [private.json(), second.json()], "total": 3, "page": 1}
        assert await page(2) == {"items": [first.json()], "total": 3, "page": 2}

        removed = await api_client.delete(
            f"/api/v1/boards/{board['id']}/members/{author_id}", headers=auth(owner_token)
        )
        assert removed.status_code == 204, removed.text
        assert await page(2) == {"items": [second.json(), first.json()], "total": 2, "page": 1}

        deleted = await api_client.delete(
            f"/api/v1/social/posts/{second.json()['id']}", headers=auth(author_token)
        )
        assert deleted.status_code == 204, deleted.text
        assert await page(1) == {"items": [first.json()], "total": 1, "page": 1}


class TestSocialComments:
    async def test_threads_listagem_validacao_e_exclusao(self, api_client):
        ana_token, _ = await register(api_client, "ana@example.com")
        beto_token, _ = await register(api_client, "beto@example.com")
        carla_token, _ = await register(api_client, "carla@example.com")
        mod_token, _ = await register(api_client, "mod@example.com", superuser=True)

        post_id = (await create_post(api_client, ana_token, "Vamos conversar")).json()["id"]
        other_post_id = (await create_post(api_client, ana_token, "Outra")).json()["id"]

        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments",
                json={"content": "  "},
                headers=auth(beto_token),
            )
        ).status_code == 422
        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments",
                json={"content": "x" * 501},
                headers=auth(beto_token),
            )
        ).status_code == 422

        root_res = await api_client.post(
            f"/api/v1/social/posts/{post_id}/comments",
            json={"content": "Primeiro comentário"},
            headers=auth(beto_token),
        )
        assert root_res.status_code == 201, root_res.text
        root = root_res.json()
        assert root["post_id"] == post_id
        assert root["parent_id"] is None
        assert root["author"]["nome"] == "Beto"
        assert "email" not in root["author"]
        assert "beto@example.com" not in root_res.text
        assert root["can_delete"] is True

        reply_res = await api_client.post(
            f"/api/v1/social/posts/{post_id}/comments",
            json={"content": "Resposta", "parent_id": root["id"]},
            headers=auth(carla_token),
        )
        assert reply_res.status_code == 201, reply_res.text
        reply = reply_res.json()
        assert reply["parent_id"] == root["id"]
        assert reply["can_delete"] is True

        nested_res = await api_client.post(
            f"/api/v1/social/posts/{post_id}/comments",
            json={"content": "Resposta aninhada", "parent_id": reply["id"]},
            headers=auth(ana_token),
        )
        assert nested_res.status_code == 201, nested_res.text
        nested = nested_res.json()
        assert nested["parent_id"] == reply["id"]
        assert nested["can_delete"] is True

        invalid_parent = await api_client.post(
            f"/api/v1/social/posts/{post_id}/comments",
            json={"content": "Sem pai", "parent_id": str(uuid.uuid4())},
            headers=auth(beto_token),
        )
        assert invalid_parent.status_code == 404

        other_post_comment = await api_client.post(
            f"/api/v1/social/posts/{other_post_id}/comments",
            json={"content": "Outro post", "parent_id": root["id"]},
            headers=auth(beto_token),
        )
        assert other_post_comment.status_code == 400

        listed = await api_client.get(
            f"/api/v1/social/posts/{post_id}/comments", headers=auth(ana_token)
        )
        assert listed.status_code == 200, listed.text
        assert "ana@example.com" not in listed.text
        comments = listed.json()
        assert [comment["id"] for comment in comments] == [
            root["id"],
            reply["id"],
            nested["id"],
        ]
        assert [comment["can_delete"] for comment in comments] == [False, False, True]

        feed = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        item = next(entry for entry in feed.json()["items"] if entry["id"] == post_id)
        assert item["comments_count"] == 3

        # Outro participante não pode excluir comentário alheio.
        assert (
            await api_client.delete(
                f"/api/v1/social/comments/{root['id']}", headers=auth(carla_token)
            )
        ).status_code == 403
        # Ser autor da publicação não dá poder sobre comentários de terceiros.
        assert (
            await api_client.delete(
                f"/api/v1/social/comments/{reply['id']}", headers=auth(ana_token)
            )
        ).status_code == 403

        # Moderador pode excluir qualquer comentário.
        mod_delete = await api_client.delete(
            f"/api/v1/social/comments/{reply['id']}", headers=auth(mod_token)
        )
        assert mod_delete.status_code == 204
        remaining = await api_client.get(
            f"/api/v1/social/posts/{post_id}/comments", headers=auth(ana_token)
        )
        remaining_ids = [comment["id"] for comment in remaining.json()]
        # A resposta aninhada era filha de reply e foi removida em cascata.
        assert remaining_ids == [root["id"]]

        # Autor exclui a própria raiz; respostas remanescentes somem em cascata.
        own_delete = await api_client.delete(
            f"/api/v1/social/comments/{root['id']}", headers=auth(beto_token)
        )
        assert own_delete.status_code == 204
        empty = await api_client.get(
            f"/api/v1/social/posts/{post_id}/comments", headers=auth(ana_token)
        )
        assert empty.json() == []

    async def test_comentarios_em_projeto_privado_respeitam_visibilidade(self, api_client):
        owner_token, owner_id = await register(api_client, "owner@example.com")
        outsider_token, _ = await register(api_client, "outsider@example.com")
        board = await create_board(api_client, owner_token, "Privado")
        post = await create_post(api_client, owner_token, "Só do time", board["id"])
        assert post.status_code == 201
        post_id = post.json()["id"]

        assert (
            await api_client.post(
                f"/api/v1/social/posts/{post_id}/comments",
                json={"content": "Intruso"},
                headers=auth(outsider_token),
            )
        ).status_code == 404

        comment = await api_client.post(
            f"/api/v1/social/posts/{post_id}/comments",
            json={"content": "Do dono"},
            headers=auth(owner_token),
        )
        assert comment.status_code == 201
        assert (
            await api_client.delete(
                f"/api/v1/social/comments/{comment.json()['id']}",
                headers=auth(outsider_token),
            )
        ).status_code == 404


class TestSocialCosmeticosEErros:
    async def test_feed_inclui_cosmeticos_equipados_do_autor(self, api_client):
        ana_token, ana_id = await register(api_client, "ana@example.com")
        token_key = await seed_equipped_cosmetic(api_client, ana_id)
        post = await create_post(api_client, ana_token, "Com cosmético")
        assert post.status_code == 201
        equipped = post.json()["author"]["cosmeticos_equipados"]
        assert equipped["moldura"]["token_key"] == token_key
        assert equipped["capa"] is None
        assert equipped["efeito"] is None
        assert equipped["titulo"] is None

        feed = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        assert feed.json()["items"][0]["author"]["cosmeticos_equipados"]["moldura"][
            "slug"
        ] == "neon-violeta"

    async def test_feed_e_defensivo_quando_loja_falha(self, api_client, monkeypatch):
        ana_token, _ = await register(api_client, "ana@example.com")
        post = await create_post(api_client, ana_token, "Sem loja")
        assert post.status_code == 201

        async def boom(*args, **kwargs):
            raise RuntimeError("Loja indisponível")

        monkeypatch.setattr(loja_manager, "get_equipped_map_batch", boom)
        feed = await api_client.get("/api/v1/social/posts", headers=auth(ana_token))
        assert feed.status_code == 200, feed.text
        equipped = feed.json()["items"][0]["author"]["cosmeticos_equipados"]
        assert equipped == {
            "moldura": None,
            "capa": None,
            "efeito": None,
            "titulo": None,
        }
