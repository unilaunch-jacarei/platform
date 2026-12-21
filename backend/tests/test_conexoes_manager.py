"""Testes do ConexaoManager: regras de persistência e retry concorrente."""

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.conexoes.manager import ConexaoManager
from backend.domains.conexoes.models import Conexao
from backend.domains.usuarios.models import User
from backend.error import NotFoundError, UnprocessableEntityError


@pytest_asyncio.fixture
async def conexao_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def ana(conexao_session: AsyncSession) -> User:
    user = User(
        email="ana.manager@example.com",
        hashed_password="h",
        nome="Ana",
        is_active=True,
    )
    conexao_session.add(user)
    await conexao_session.commit()
    await conexao_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def bia(conexao_session: AsyncSession) -> User:
    user = User(
        email="bia.manager@example.com",
        hashed_password="h",
        nome="Bia",
        is_active=True,
    )
    conexao_session.add(user)
    await conexao_session.commit()
    await conexao_session.refresh(user)
    return user


@pytest.mark.asyncio
async def test_seguir_a_si_mesmo_lanca_unprocessable(conexao_session, ana):
    manager = ConexaoManager()

    with pytest.raises(UnprocessableEntityError, match="seguir a si mesmo"):
        await manager.seguir(conexao_session, ana, ana.id)


@pytest.mark.asyncio
async def test_seguir_usuario_inexistente_lanca_not_found(conexao_session, ana):
    manager = ConexaoManager()

    with pytest.raises(NotFoundError, match="Usuário não encontrado"):
        await manager.seguir(conexao_session, ana, uuid.uuid4())


@pytest.mark.asyncio
async def test_seguir_e_idempotente_no_manager(conexao_session, ana, bia):
    manager = ConexaoManager()

    primeiro = await manager.seguir(conexao_session, ana, bia.id)
    segundo = await manager.seguir(conexao_session, ana, bia.id)

    assert primeiro.seguindo is True
    assert segundo.seguindo is True
    existentes = await conexao_session.scalars(select(Conexao))
    assert len(list(existentes)) == 1


@pytest.mark.asyncio
async def test_estado_reflete_seguir_e_me_segue(conexao_session, ana, bia):
    manager = ConexaoManager()
    await manager.seguir(conexao_session, ana, bia.id)

    estado = await manager.estado(conexao_session, ana, bia)

    assert estado.seguindo is True
    assert estado.me_segue is False
    assert estado.colegas is False


@pytest.mark.asyncio
async def test_deixar_de_seguir_a_si_mesmo_lanca_unprocessable(conexao_session, ana):
    manager = ConexaoManager()

    with pytest.raises(UnprocessableEntityError, match="deixar de seguir a si mesmo"):
        await manager.deixar_de_seguir(conexao_session, ana, ana.id)
