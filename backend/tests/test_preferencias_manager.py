import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.database import Base
from backend.domains.configuracoes.manager import PADRAO, Preferencias, preferencias_manager
from backend.domains.configuracoes.models import PreferenciasUsuario, Tema
from backend.domains.usuarios.models import User


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


async def _make_user(session: AsyncSession, email: str = "membro@example.com") -> User:
    user = User(email=email, hashed_password="hashed_dummy_password", nome="Membro")
    session.add(user)
    await session.commit()
    return user


async def _count_rows(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(PreferenciasUsuario))


async def test_leitura_sem_linha_devolve_padroes_sem_criar_registro(session: AsyncSession) -> None:
    user = await _make_user(session)

    preferencias = await preferencias_manager.ler(session, user.id)

    assert preferencias == PADRAO
    assert preferencias.tema is Tema.DARK
    assert preferencias.notificar_interacoes is True
    assert preferencias.notificar_badges is True
    assert preferencias.notificar_tarefas is True
    assert await _count_rows(session) == 0


async def test_salvar_cria_a_linha_e_a_leitura_segue_os_valores(session: AsyncSession) -> None:
    user = await _make_user(session)
    escolhidas = Preferencias(
        tema=Tema.LIGHT,
        notificar_interacoes=False,
        notificar_badges=False,
        notificar_tarefas=True,
    )

    await preferencias_manager.salvar(session, user.id, escolhidas)

    assert await preferencias_manager.ler(session, user.id) == escolhidas
    assert await _count_rows(session) == 1


async def test_salvar_repetidamente_substitui_a_mesma_linha(session: AsyncSession) -> None:
    user = await _make_user(session)

    await preferencias_manager.salvar(session, user.id, Preferencias(tema=Tema.LIGHT))
    await preferencias_manager.salvar(
        session,
        user.id,
        Preferencias(
            tema=Tema.SYSTEM,
            notificar_interacoes=True,
            notificar_badges=False,
            notificar_tarefas=False,
        ),
    )

    assert await _count_rows(session) == 1
    assert await preferencias_manager.ler(session, user.id) == Preferencias(
        tema=Tema.SYSTEM,
        notificar_interacoes=True,
        notificar_badges=False,
        notificar_tarefas=False,
    )


async def test_preferencias_ficam_isoladas_por_usuario(session: AsyncSession) -> None:
    primeira = await _make_user(session, "primeira@example.com")
    segunda = await _make_user(session, "segunda@example.com")

    await preferencias_manager.salvar(session, primeira.id, Preferencias(tema=Tema.LIGHT))
    await preferencias_manager.salvar(session, segunda.id, Preferencias(tema=Tema.SYSTEM))

    assert (await preferencias_manager.ler(session, primeira.id)).tema is Tema.LIGHT
    assert (await preferencias_manager.ler(session, segunda.id)).tema is Tema.SYSTEM
