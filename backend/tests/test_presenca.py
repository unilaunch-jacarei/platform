"""Testes da Presença do próprio usuário (#180).

A Presença é um indicador ao vivo do que o participante está fazendo na
plataforma. Por enquanto o backend guarda apenas o estado escolhido pela
pessoa (Online / Focado / Invisível), exposto em ``GET/PATCH /usuarios/me/presenca``.
"""

from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.boards.models import Board, BoardMember
from backend.domains.ponto.models import TimeEntry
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


async def _user_id_by_email(client: AsyncClient, email: str):
    async with client.session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        return user.id


class TestPresencaViva:
    @pytest.mark.asyncio
    async def test_ping_registra_atividade_projeto_e_timestamp(self, presenca_client):
        token = await register_and_login(presenca_client, "ana@unilaunch.org")
        user_id = await _user_id_by_email(presenca_client, "ana@unilaunch.org")

        async with presenca_client.session_factory() as session:
            board = Board(title="Portal ONG", owner_id=user_id)
            session.add(board)
            await session.commit()
            board_id = board.id

        response = await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "No Quadro do Projeto", "projeto_id": str(board_id)},
            headers=auth(token),
        )
        assert response.status_code == 200, response.text
        data = response.json()
        assert data["ok"] is True
        assert data["visto_em"] is not None

        async with presenca_client.session_factory() as session:
            user = await session.scalar(select(User).where(User.id == user_id))
            assert user is not None
            assert user.presenca_atividade == "No Quadro do Projeto"
            assert user.presenca_projeto_id == board_id
            assert user.presenca_visto_em is not None

    @pytest.mark.asyncio
    async def test_ping_rejeita_atividade_acima_do_limite_e_sem_token(self, presenca_client):
        sem_token = await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping", json={"atividade": "Oi"}
        )
        assert sem_token.status_code == 401

        token = await register_and_login(presenca_client, "bia@unilaunch.org")
        invalido = await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "x" * 256},
            headers=auth(token),
        )
        assert invalido.status_code == 422

    @pytest.mark.asyncio
    async def test_ativos_retorna_apenas_conexoes_e_colegas_sem_email(self, presenca_client):
        eu_token = await register_and_login(presenca_client, "eu@unilaunch.org")
        seguido_token = await register_and_login(presenca_client, "seguido@unilaunch.org")
        seguidor_token = await register_and_login(presenca_client, "seguidor@unilaunch.org")
        colega_token = await register_and_login(presenca_client, "colega@unilaunch.org")
        estranho_token = await register_and_login(presenca_client, "estranho@unilaunch.org")

        eu_id = await _user_id_by_email(presenca_client, "eu@unilaunch.org")
        seguido_id = await _user_id_by_email(presenca_client, "seguido@unilaunch.org")
        colega_id = await _user_id_by_email(presenca_client, "colega@unilaunch.org")
        seguidor_id = await _user_id_by_email(presenca_client, "seguidor@unilaunch.org")
        estranho_id = await _user_id_by_email(presenca_client, "estranho@unilaunch.org")

        # eu sigo seguido
        r = await presenca_client.post(
            f"/api/v1/usuarios/{seguido_id}/seguir", headers=auth(eu_token)
        )
        assert r.status_code == 200, r.text
        # seguidor me segue
        r = await presenca_client.post(
            f"/api/v1/usuarios/{eu_id}/seguir", headers=auth(seguidor_token)
        )
        assert r.status_code == 200, r.text
        # colega divide um Projeto comigo
        async with presenca_client.session_factory() as session:
            board = Board(title="App Comunitário", owner_id=eu_id)
            session.add(board)
            await session.flush()
            session.add(BoardMember(board_id=board.id, user_id=eu_id, role="owner"))
            session.add(BoardMember(board_id=board.id, user_id=colega_id, role="member"))
            await session.commit()

        # todos enviam ping
        for tok, ativ in [
            (seguido_token, "Explorando o Início"),
            (seguidor_token, "No Currículo Vivo"),
            (colega_token, "No Quadro do Projeto"),
            (estranho_token, "Segredo"),
        ]:
            resp = await presenca_client.post(
                "/api/v1/usuarios/me/presenca/ping",
                json={"atividade": ativ},
                headers=auth(tok),
            )
            assert resp.status_code == 200, resp.text

        response = await presenca_client.get("/api/v1/presenca/ativos", headers=auth(eu_token))
        assert response.status_code == 200, response.text
        items = response.json()
        ids = {item["usuario_id"] for item in items}

        assert str(seguido_id) in ids
        assert str(seguidor_id) in ids
        assert str(colega_id) in ids
        assert str(estranho_id) not in ids
        assert str(eu_id) not in ids

        for item in items:
            assert "email" not in item

    @pytest.mark.asyncio
    async def test_ttl_de_5_minutos_expira_ping_antigo(self, presenca_client):
        eu_token = await register_and_login(presenca_client, "eu@unilaunch.org")
        rec_token = await register_and_login(presenca_client, "recente@unilaunch.org")
        exp_token = await register_and_login(presenca_client, "expirado@unilaunch.org")

        rec_id = await _user_id_by_email(presenca_client, "recente@unilaunch.org")
        exp_id = await _user_id_by_email(presenca_client, "expirado@unilaunch.org")

        await presenca_client.post(f"/api/v1/usuarios/{rec_id}/seguir", headers=auth(eu_token))
        await presenca_client.post(f"/api/v1/usuarios/{exp_id}/seguir", headers=auth(eu_token))

        await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "No Início"},
            headers=auth(rec_token),
        )
        await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "No Quadro"},
            headers=auth(exp_token),
        )

        # Retrocede expirado para 6 minutos atrás
        async with presenca_client.session_factory() as session:
            exp_user = await session.scalar(select(User).where(User.id == exp_id))
            assert exp_user is not None
            exp_user.presenca_visto_em = datetime.now(UTC) - timedelta(minutes=6)
            await session.commit()

        response = await presenca_client.get("/api/v1/presenca/ativos", headers=auth(eu_token))
        assert response.status_code == 200, response.text
        por_id = {item["usuario_id"]: item for item in response.json()}

        assert por_id[str(rec_id)]["ativo"] is True
        assert por_id[str(rec_id)]["estado"] == "online"
        assert por_id[str(rec_id)]["atividade"] == "No Início"

        assert por_id[str(exp_id)]["ativo"] is False
        assert por_id[str(exp_id)]["estado"] == "offline"
        assert por_id[str(exp_id)]["atividade"] is None

    @pytest.mark.asyncio
    async def test_ponto_ativo_vence_rota_mesmo_sem_ping_recente(self, presenca_client):
        eu_token = await register_and_login(presenca_client, "eu@unilaunch.org")
        dev_token = await register_and_login(presenca_client, "dev@unilaunch.org")

        eu_id = await _user_id_by_email(presenca_client, "eu@unilaunch.org")
        dev_id = await _user_id_by_email(presenca_client, "dev@unilaunch.org")
        await presenca_client.post(f"/api/v1/usuarios/{dev_id}/seguir", headers=auth(eu_token))

        async with presenca_client.session_factory() as session:
            board = Board(title="Portal UniLaunch", owner_id=eu_id)
            session.add(board)
            await session.flush()
            session.add(TimeEntry(user_id=dev_id, board_id=board.id))
            await session.commit()
            board_id = board.id

        # Mesmo com ping de rota diferente e antigo (10 min atrás), Ponto ativo vence.
        await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "Explorando Oportunidades"},
            headers=auth(dev_token),
        )
        async with presenca_client.session_factory() as session:
            dev = await session.scalar(select(User).where(User.id == dev_id))
            assert dev is not None
            dev.presenca_visto_em = datetime.now(UTC) - timedelta(minutes=10)
            await session.commit()

        response = await presenca_client.get("/api/v1/presenca/ativos", headers=auth(eu_token))
        assert response.status_code == 200, response.text
        item = next(i for i in response.json() if i["usuario_id"] == str(dev_id))

        assert item["ativo"] is True
        assert item["estado"] == "focado"
        assert item["atividade"] == "Trabalhando em Portal UniLaunch"
        assert item["projeto_id"] == str(board_id)
        assert item["projeto_titulo"] == "Portal UniLaunch"

    @pytest.mark.asyncio
    async def test_invisivel_oculta_status_rota_e_ponto_para_terceiros(self, presenca_client):
        eu_token = await register_and_login(presenca_client, "eu@unilaunch.org")
        inv_token = await register_and_login(presenca_client, "inv@unilaunch.org")

        eu_id = await _user_id_by_email(presenca_client, "eu@unilaunch.org")
        inv_id = await _user_id_by_email(presenca_client, "inv@unilaunch.org")
        await presenca_client.post(f"/api/v1/usuarios/{inv_id}/seguir", headers=auth(eu_token))

        async with presenca_client.session_factory() as session:
            board = Board(title="Projeto Secreto", owner_id=eu_id)
            session.add(board)
            await session.flush()
            session.add(TimeEntry(user_id=inv_id, board_id=board.id))
            await session.commit()
            board_id = board.id

        await presenca_client.patch(
            "/api/v1/usuarios/me/presenca", json={"estado": "invisivel"}, headers=auth(inv_token)
        )
        await presenca_client.post(
            "/api/v1/usuarios/me/presenca/ping",
            json={"atividade": "No Quadro", "projeto_id": str(board_id)},
            headers=auth(inv_token),
        )

        response = await presenca_client.get("/api/v1/presenca/ativos", headers=auth(eu_token))
        assert response.status_code == 200, response.text
        item = next(i for i in response.json() if i["usuario_id"] == str(inv_id))

        assert item["estado"] == "offline"
        assert item["ativo"] is False
        assert item["atividade"] is None
        assert item["projeto_id"] is None
        assert item["projeto_titulo"] is None

    @pytest.mark.asyncio
    async def test_ativos_sem_token_retorna_401(self, presenca_client):
        response = await presenca_client.get("/api/v1/presenca/ativos")
        assert response.status_code == 401
