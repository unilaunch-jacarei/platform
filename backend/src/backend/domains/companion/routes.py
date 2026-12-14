import uuid
from datetime import datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from backend.config import Settings, get_settings
from backend.database import get_db
from backend.domains.companion.manager import companion_manager
from backend.domains.companion.schemas import (
    BoardScreenshotsRead,
    BoardWorkHoursRead,
    CompanionProjectRead,
    CompanionTaskRead,
    CompanionUserRead,
    HeartbeatRead,
    ScreenshotRead,
    StartWorkRequest,
    WorkHoursSummaryRead,
    WorkHourTotalRead,
    WorkSessionPage,
    WorkSessionRead,
)
from backend.domains.companion.storage import ScreenshotStorage
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.error import PayloadTooLargeError
from backend.infra.limiter import limiter

companion_router = APIRouter(prefix="/companion", tags=["companion"])
screenshots_router = APIRouter(tags=["screenshots"])


def get_screenshot_storage(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ScreenshotStorage:
    return ScreenshotStorage(settings.screenshot_dir, settings.screenshot_encryption_key)


CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Storage = Annotated[ScreenshotStorage, Depends(get_screenshot_storage)]


@companion_router.get("/me", response_model=CompanionUserRead)
async def companion_me(current_user: CurrentUser) -> CompanionUserRead:
    """Retorna o perfil usado pelo companion para validar a sessão."""
    return CompanionUserRead.model_validate(current_user)


@companion_router.get("/projects", response_model=list[CompanionProjectRead])
async def list_companion_projects(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[CompanionProjectRead]:
    """Lista os projetos acessíveis e quantas tarefas do usuário estão em andamento."""
    return await companion_manager.list_projects(session, current_user)


@companion_router.get("/tasks", response_model=list[CompanionTaskRead])
async def list_companion_tasks(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[CompanionTaskRead]:
    """Lista somente tarefas atribuídas ao usuário em colunas de andamento."""
    return await companion_manager.list_in_progress_tasks(session, current_user)


@companion_router.get("/hours", response_model=list[WorkHourTotalRead])
async def list_my_work_hours(
    current_user: CurrentUser,
    session: DatabaseSession,
) -> list[WorkHourTotalRead]:
    """Total acumulado de horas encerradas do usuário, por projeto."""
    return await companion_manager.user_hours(session, current_user)


@companion_router.get("/hours/resumo", response_model=WorkHoursSummaryRead)
async def get_my_hours_summary(
    current_user: CurrentUser,
    session: DatabaseSession,
    inicio: Annotated[datetime | None, Query()] = None,
    fim: Annotated[datetime | None, Query()] = None,
    projeto: Annotated[uuid.UUID | None, Query()] = None,
) -> WorkHoursSummaryRead:
    """Resumo das horas encerradas; ``inicio`` e ``fim`` (exclusivo) em São Paulo."""
    return await companion_manager.hours_summary(
        session,
        current_user,
        start=inicio,
        end=fim,
        board_id=projeto,
    )


@companion_router.get("/boards/{board_id}/hours", response_model=BoardWorkHoursRead)
async def list_board_work_hours(
    board_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> BoardWorkHoursRead:
    """Total do projeto por membro; restrito a owner/admin do quadro."""
    return await companion_manager.board_hours(session, current_user, board_id)


@companion_router.get("/sessions", response_model=WorkSessionPage)
async def list_my_work_sessions(
    current_user: CurrentUser,
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
    inicio: Annotated[datetime | None, Query()] = None,
    fim: Annotated[datetime | None, Query()] = None,
    projeto: Annotated[uuid.UUID | None, Query()] = None,
) -> WorkSessionPage:
    """Histórico paginado das sessões encerradas; ``fim`` é exclusivo em São Paulo."""
    return await companion_manager.list_sessions(
        session,
        current_user,
        limit=limit,
        cursor=cursor,
        start=inicio,
        end=fim,
        board_id=projeto,
    )


@companion_router.get("/sessions/active", response_model=WorkSessionRead | None)
async def get_active_work_session(
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: AppSettings,
) -> WorkSessionRead | None:
    """Recupera o trabalho ativo para retomar o cronômetro após reabrir o app."""
    return await companion_manager.get_active_session(session, current_user, settings)


@companion_router.post(
    "/sessions",
    response_model=WorkSessionRead,
    status_code=status.HTTP_201_CREATED,
)
async def start_work_session(
    data: StartWorkRequest,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: AppSettings,
) -> WorkSessionRead:
    """Inicia a contabilização de tempo em uma tarefa atribuída e em andamento."""
    return await companion_manager.start_session(session, current_user, data.task_id, settings)


@companion_router.post(
    "/sessions/{session_id}/heartbeat",
    response_model=HeartbeatRead,
)
async def heartbeat_work_session(
    session_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: AppSettings,
) -> HeartbeatRead:
    """Mantém a sessão viva e devolve o tempo autoritativo do servidor."""
    work_session = await companion_manager.heartbeat(session, current_user, session_id, settings)
    return HeartbeatRead(
        session=work_session,
        elapsed_seconds=work_session.duration_seconds,
    )


@companion_router.post(
    "/sessions/{session_id}/stop",
    response_model=WorkSessionRead,
)
async def stop_work_session(
    session_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: AppSettings,
) -> WorkSessionRead:
    """Encerra a sessão; a duração é calculada no servidor."""
    return await companion_manager.stop_session(session, current_user, session_id, settings)


@companion_router.post(
    "/sessions/{session_id}/screenshots",
    response_model=ScreenshotRead,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("12/minute")
async def upload_work_screenshot(
    request: Request,
    session_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    settings: AppSettings,
    storage: Storage,
    file: Annotated[UploadFile, File()],
    capture_id: Annotated[uuid.UUID, Form()],
    captured_at: Annotated[datetime, Form()],
    monitor_label: Annotated[str | None, Form()] = None,
) -> ScreenshotRead:
    """Recebe uma captura autenticada e a persiste criptografada em repouso."""
    raw = await file.read(settings.screenshot_max_bytes + 1)
    if len(raw) > settings.screenshot_max_bytes:
        raise PayloadTooLargeError("A captura excede o tamanho máximo permitido")

    return await companion_manager.store_screenshot(
        session,
        current_user,
        session_id,
        storage,
        settings,
        raw=raw,
        client_capture_id=capture_id,
        captured_at=captured_at,
        monitor_label=monitor_label,
    )


@screenshots_router.get(
    "/boards/{board_id}/screenshots",
    response_model=BoardScreenshotsRead,
)
async def list_board_screenshots(
    board_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
) -> BoardScreenshotsRead:
    """Agrupa as capturas do quadro por tarefa para o painel do cliente."""
    return await companion_manager.board_screenshots(session, current_user, board_id)


@screenshots_router.get("/screenshots/{screenshot_id}")
@limiter.exempt
async def get_screenshot_content(
    screenshot_id: uuid.UUID,
    current_user: CurrentUser,
    session: DatabaseSession,
    storage: Storage,
) -> Response:
    """Entrega o conteúdo descriptografado apenas a membros do quadro."""
    payload, content_type, identifier = await companion_manager.get_screenshot_content(
        session, current_user, screenshot_id, storage
    )
    extension = "png" if content_type == "image/png" else "jpg"
    return Response(
        content=payload,
        media_type=content_type,
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="captura-{identifier}.{extension}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
