import uuid

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.config import Settings, get_settings
from backend.database import Base, get_db
from backend.domains.configuracoes.models import PreferenciasUsuario
from backend.domains.usuarios.models import User
from backend.infra.limiter import limiter
from backend.main import create_app

PASSWORD = "SenhaConfig12345"
NOVA_SENHA = "NovaSenhaConfig12345"
PADROES = {
    "tema": "dark",
    "notificar_interacoes": True,
    "notificar_badges": True,
    "notificar_tarefas": True,
}


@pytest_asyncio.fixture
async def configuracoes_client():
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


async def register(client: AsyncClient, email: str, nome: str = "Membro") -> tuple[str, str]:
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
    return login.json()["access_token"], response.json()["id"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def count_rows(client: AsyncClient) -> int:
    async with client.session_factory() as session:
        return await session.scalar(select(func.count()).select_from(PreferenciasUsuario))


async def read_user(client: AsyncClient, user_id: str) -> User:
    async with client.session_factory() as session:
        user = await session.get(User, uuid.UUID(user_id))
        assert user is not None
        return user


async def login_status(client: AsyncClient, email: str, password: str) -> int:
    response = await client.post(
        "/api/v1/auth/jwt/login",
        data={"username": email, "password": password},
    )
    return response.status_code


async def test_rotas_exigem_sessao(configuracoes_client: AsyncClient):
    client = configuracoes_client

    leitura = await client.get("/api/v1/usuarios/me/preferencias")
    escrita = await client.put(
        "/api/v1/usuarios/me/preferencias",
        json=PADROES,
    )
    senha = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA},
    )

    assert leitura.status_code == 401
    assert escrita.status_code == 401
    assert senha.status_code == 401


async def test_leitura_devolve_padroes_sem_criar_linha(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "padroes@example.com")

    response = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token))

    assert response.status_code == 200, response.text
    assert response.json() == PADROES
    assert await count_rows(client) == 0


async def test_escrita_cria_a_linha_e_a_leitura_segue_as_escolhas(
    configuracoes_client: AsyncClient,
):
    client = configuracoes_client
    token, _ = await register(client, "escolhas@example.com")
    escolhidas = {
        "tema": "light",
        "notificar_interacoes": False,
        "notificar_badges": False,
        "notificar_tarefas": True,
    }

    escrita = await client.put(
        "/api/v1/usuarios/me/preferencias",
        json=escolhidas,
        headers=auth(token),
    )
    leitura = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token))

    assert escrita.status_code == 200, escrita.text
    assert escrita.json() == escolhidas
    assert leitura.json() == escolhidas
    assert await count_rows(client) == 1


async def test_escrita_repetida_substitui_a_linha_sem_duplicar(
    configuracoes_client: AsyncClient,
):
    client = configuracoes_client
    token, _ = await register(client, "idempotente@example.com")
    primeira = {
        "tema": "system",
        "notificar_interacoes": False,
        "notificar_badges": True,
        "notificar_tarefas": False,
    }

    for _ in range(2):
        response = await client.put(
            "/api/v1/usuarios/me/preferencias",
            json=primeira,
            headers=auth(token),
        )
        assert response.status_code == 200, response.text
        assert response.json() == primeira

    assert await count_rows(client) == 1


async def test_escrita_recusa_campo_desconhecido(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "extra@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/preferencias",
        json={**PADROES, "notificar_email": True},
        headers=auth(token),
    )

    assert response.status_code == 422, response.text
    assert await count_rows(client) == 0


async def test_escrita_recusa_tema_invalido(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "tema@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/preferencias",
        json={**PADROES, "tema": "sepia"},
        headers=auth(token),
    )

    assert response.status_code == 422, response.text
    assert "tema" in response.text
    assert await count_rows(client) == 0


async def test_preferencias_ficam_isoladas_por_usuario(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token_a, _ = await register(client, "a@example.com")
    token_b, _ = await register(client, "b@example.com")
    escolhas_a = {
        "tema": "light",
        "notificar_interacoes": False,
        "notificar_badges": False,
        "notificar_tarefas": False,
    }

    salva = await client.put(
        "/api/v1/usuarios/me/preferencias",
        json=escolhas_a,
        headers=auth(token_a),
    )
    leitura_b = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token_b))
    leitura_a = await client.get("/api/v1/usuarios/me/preferencias", headers=auth(token_a))

    assert salva.status_code == 200, salva.text
    assert leitura_b.json() == PADROES
    assert leitura_a.json() == escolhas_a


async def test_troca_de_senha_com_senha_atual_correta(configuracoes_client: AsyncClient):
    client = configuracoes_client
    email = "troca@example.com"
    token, _ = await register(client, email)

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA},
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    corpo = response.json()
    assert corpo["outras_sessoes_validas"] is True
    assert corpo["validade_do_token_segundos"] == client.settings.jwt_lifetime_seconds
    assert corpo["mensagem"]
    assert await login_status(client, email, PASSWORD) == 400
    assert await login_status(client, email, NOVA_SENHA) == 200


async def test_troca_de_senha_nao_invalida_tokens_existentes(
    configuracoes_client: AsyncClient,
):
    client = configuracoes_client
    token, _ = await register(client, "token@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA},
        headers=auth(token),
    )
    sessao = await client.get("/api/v1/usuarios/me", headers=auth(token))

    assert response.status_code == 200, response.text
    assert sessao.status_code == 200, sessao.text


async def test_troca_de_senha_nao_altera_permissoes(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, user_id = await register(client, "permissoes@example.com")
    antes = await read_user(client, user_id)

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA},
        headers=auth(token),
    )
    depois = await read_user(client, user_id)

    assert response.status_code == 200, response.text
    assert depois.is_active is antes.is_active
    assert depois.is_superuser is antes.is_superuser
    assert depois.is_verified is antes.is_verified


async def test_troca_de_senha_recusa_senha_atual_incorreta(configuracoes_client: AsyncClient):
    client = configuracoes_client
    email = "atual@example.com"
    token, _ = await register(client, email)

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": "SenhaErrada12345", "senha_nova": NOVA_SENHA},
        headers=auth(token),
    )

    assert response.status_code == 400, response.text
    assert response.json()["error"] == "Senha atual incorreta"
    assert await login_status(client, email, PASSWORD) == 200


async def test_troca_de_senha_recusa_senha_nova_curta(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "curta@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": "curta12"},
        headers=auth(token),
    )

    assert response.status_code == 422, response.text
    assert "senha_nova" in response.text


async def test_troca_de_senha_recusa_senha_nova_igual_a_atual(
    configuracoes_client: AsyncClient,
):
    client = configuracoes_client
    token, _ = await register(client, "igual@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": PASSWORD},
        headers=auth(token),
    )

    assert response.status_code == 422, response.text
    assert response.json()["error"] == "A nova senha deve ser diferente da senha atual"


async def test_troca_de_senha_tem_limite_de_tentativas(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "limite@example.com")

    for _ in range(5):
        response = await client.put(
            "/api/v1/usuarios/me/senha",
            json={"senha_atual": "SenhaErrada12345", "senha_nova": NOVA_SENHA},
            headers=auth(token),
        )
        assert response.status_code == 400, response.text

    bloqueada = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA},
        headers=auth(token),
    )

    assert bloqueada.status_code == 429, bloqueada.text
    assert bloqueada.json()["code"] == "rate_limit_exceeded"


async def test_troca_de_senha_recusa_campo_desconhecido(configuracoes_client: AsyncClient):
    client = configuracoes_client
    token, _ = await register(client, "extra-senha@example.com")

    response = await client.put(
        "/api/v1/usuarios/me/senha",
        json={"senha_atual": PASSWORD, "senha_nova": NOVA_SENHA, "confirmar": NOVA_SENHA},
        headers=auth(token),
    )

    assert response.status_code == 422, response.text
