import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.boards.dependencies import (
    ensure_assignable_user,
    get_column_board_id,
    get_task_board_id,
    require_board_role,
    require_task_board_role,
    require_user_board_role,
)
from backend.domains.boards.manager import board_manager
from backend.domains.boards.models import BoardRole
from backend.domains.boards.schemas import (
    BoardColumnCreate,
    BoardColumnRead,
    BoardColumnUpdate,
    BoardCreate,
    BoardMemberCreate,
    BoardMemberRead,
    BoardMemberUpdate,
    BoardRead,
    BoardUpdate,
    TaskActivityItemRead,
    TaskActivityPage,
    TaskAuditLogResponse,
    TaskCommentCreate,
    TaskCommentRead,
    TaskCommentWrite,
    TaskCreate,
    TaskDetailRead,
    TaskRead,
    TaskUpdate,
    TechnologyAdminRead,
    TechnologyMergeInput,
    TechnologyRead,
)
from backend.domains.leads.models import CatalogStatus
from backend.domains.usuarios.auth import current_active_user, current_superuser
from backend.domains.usuarios.models import User
from backend.infra.limiter import get_user_or_client_address, limiter

boards_router = APIRouter(prefix="/boards", tags=["boards"])


# --- Operações de Boards ---


@boards_router.get("", response_model=list[BoardRead])
async def list_boards(
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[BoardRead]:
    """Lista os quadros acessíveis ao usuário autenticado."""
    boards = await board_manager.list(session, current_user)
    return [BoardRead.model_validate(board) for board in boards]


@boards_router.get("/catalog/technologies", response_model=list[TechnologyRead])
async def search_technologies(
    _current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(default="", max_length=255),
    limit: int = Query(default=10, ge=1, le=20),
) -> list[TechnologyRead]:
    """Busca Tecnologias aprovadas pelo nome normalizado para o formulário da Tarefa."""
    technologies = await board_manager.search_technologies(session, q, limit)
    return [TechnologyRead.model_validate(technology) for technology in technologies]


@boards_router.get(
    "/catalog/technologies/admin",
    response_model=list[TechnologyAdminRead],
)
async def list_admin_technologies(
    _user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
    catalog_status: CatalogStatus | None = Query(default=CatalogStatus.PENDING, alias="status"),
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[TechnologyAdminRead]:
    """Lista Tecnologias do catálogo administrativo por status."""
    technologies = await board_manager.list_technologies(session, catalog_status, limit, offset)
    return [TechnologyAdminRead.model_validate(technology) for technology in technologies]


@boards_router.patch(
    "/catalog/technologies/{technology_id}/approve",
    response_model=TechnologyAdminRead,
)
async def approve_admin_technology(
    technology_id: uuid.UUID,
    user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TechnologyAdminRead:
    """Aprova uma Tecnologia pendente registrando quem revisou."""
    technology = await board_manager.approve_technology(session, technology_id, user.id)
    return TechnologyAdminRead.model_validate(technology)


@boards_router.post(
    "/catalog/technologies/{technology_id}/merge",
    response_model=TechnologyAdminRead,
)
async def merge_admin_technology(
    technology_id: uuid.UUID,
    data: TechnologyMergeInput,
    user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TechnologyAdminRead:
    """Mescla uma Tecnologia em outra e transfere os vínculos das Tarefas."""
    technology = await board_manager.merge_technology(
        session, technology_id, data.target_id, user.id
    )
    return TechnologyAdminRead.model_validate(technology)


@boards_router.get("/{board_id}", response_model=BoardRead)
async def get_board(
    board_id: uuid.UUID,
    _role: Annotated[
        BoardRole,
        Depends(
            require_board_role(
                [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardRead:
    """Obtém os detalhes de um quadro específico pelo ID."""
    board = await board_manager.get(session, board_id)
    return BoardRead.model_validate(board)


@boards_router.post(
    "",
    response_model=BoardRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_board(
    data: BoardCreate,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardRead:
    """Cria um novo quadro e vincula o usuário criador como OWNER."""
    board = await board_manager.create(session, data, owner_id=current_user.id)
    return BoardRead.model_validate(board)


@boards_router.patch("/{board_id}", response_model=BoardRead)
async def update_board(
    board_id: uuid.UUID,
    data: BoardUpdate,
    _role: Annotated[
        BoardRole,
        Depends(require_board_role([BoardRole.ADMIN, BoardRole.OWNER])),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardRead:
    """Atualiza dados de um quadro."""
    board = await board_manager.update(session, board_id, data)
    return BoardRead.model_validate(board)


@boards_router.delete("/{board_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_board(
    board_id: uuid.UUID,
    _role: Annotated[
        BoardRole,
        Depends(require_board_role([BoardRole.OWNER])),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Deleta um quadro."""
    await board_manager.delete(session, board_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Operações de Membros ---


@boards_router.get("/{board_id}/members", response_model=list[BoardMemberRead])
async def list_board_members(
    board_id: uuid.UUID,
    _role: Annotated[
        BoardRole,
        Depends(
            require_board_role(
                [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[BoardMemberRead]:
    """Lista todos os membros de um quadro específico."""
    members = await board_manager.list_members(session, board_id)
    return [BoardMemberRead.model_validate(member) for member in members]


@boards_router.post(
    "/{board_id}/members",
    response_model=BoardMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_board_member(
    board_id: uuid.UUID,
    data: BoardMemberCreate,
    _role: Annotated[
        BoardRole,
        Depends(require_board_role([BoardRole.ADMIN, BoardRole.OWNER])),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardMemberRead:
    """Adiciona um novo membro ao quadro."""
    member = await board_manager.add_member(session, board_id, data)
    return BoardMemberRead.model_validate(member)


@boards_router.patch("/{board_id}/members/{user_id}", response_model=BoardMemberRead)
async def update_board_member_role(
    board_id: uuid.UUID,
    user_id: uuid.UUID,
    data: BoardMemberUpdate,
    _role: Annotated[
        BoardRole,
        Depends(require_board_role([BoardRole.ADMIN, BoardRole.OWNER])),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardMemberRead:
    """Atualiza o papel/função de um membro no quadro."""
    member = await board_manager.update_member_role(session, board_id, user_id, data)
    return BoardMemberRead.model_validate(member)


@boards_router.delete("/{board_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_board_member(
    board_id: uuid.UUID,
    user_id: uuid.UUID,
    _role: Annotated[
        BoardRole,
        Depends(require_board_role([BoardRole.ADMIN, BoardRole.OWNER])),
    ],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Remove um membro do quadro."""
    await board_manager.remove_member(session, board_id, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Operações de Colunas ---


@boards_router.post(
    "/columns",
    response_model=BoardColumnRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_column(
    data: BoardColumnCreate,
    _user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardColumnRead:
    """Adiciona uma nova coluna a um quadro."""
    column = await board_manager.create_column(session, data)
    return BoardColumnRead.model_validate(column)


@boards_router.patch("/columns/{column_id}", response_model=BoardColumnRead)
async def update_column(
    column_id: uuid.UUID,
    data: BoardColumnUpdate,
    current_user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> BoardColumnRead:
    """Atualiza dados de uma coluna."""
    column = await board_manager.update_column(session, column_id, data, user_id=current_user.id)
    return BoardColumnRead.model_validate(column)


@boards_router.delete("/columns/{column_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_column(
    column_id: uuid.UUID,
    _user: Annotated[User, Depends(current_superuser)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Remove uma coluna."""
    await board_manager.delete_column(session, column_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Operações de Tarefas e Auditoria ---


@boards_router.post(
    "/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_task(
    data: TaskCreate,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TaskRead:
    """Cria uma nova tarefa dentro de uma coluna e registra auditoria."""
    board_id = await get_column_board_id(session, data.column_id)
    await require_user_board_role(
        session, board_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    if data.assignee_id is not None:
        await ensure_assignable_user(session, board_id, data.assignee_id)
    task = await board_manager.create_task(session, data, user_id=current_user.id)
    return TaskRead.model_validate(task)


@boards_router.get("/tasks/{task_id}", response_model=TaskDetailRead)
async def get_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TaskDetailRead:
    """Lê uma tarefa do quadro com coluna, responsável e datas."""
    await require_task_board_role(
        session,
        task_id,
        current_user,
        [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER],
    )
    task = await board_manager.get_task(session, task_id)
    return TaskDetailRead.from_task(task)


@boards_router.patch("/tasks/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TaskRead:
    """Atualiza dados de uma tarefa e registra auditoria das alterações."""
    board_id = await get_task_board_id(session, task_id)
    await require_task_board_role(
        session, task_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    if "assignee_id" in data.model_fields_set and data.assignee_id is not None:
        await ensure_assignable_user(session, board_id, data.assignee_id)
    task = await board_manager.update_task(session, task_id, data, user_id=current_user.id)
    return TaskRead.model_validate(task)


@boards_router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Remove uma tarefa do quadro registrando auditoria."""
    await require_task_board_role(
        session, task_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    await board_manager.delete_task(session, task_id, user_id=current_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@boards_router.get("/tasks/{task_id}/audit", response_model=list[TaskAuditLogResponse])
async def list_task_audit_logs(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[TaskAuditLogResponse]:
    """Lista o histórico imutável de alterações de uma tarefa."""
    await require_task_board_role(
        session,
        task_id,
        current_user,
        [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER],
    )
    logs = await board_manager.list_task_audit_logs(session, task_id)
    return [TaskAuditLogResponse.model_validate(log) for log in logs]


@boards_router.get("/tasks/{task_id}/activity", response_model=TaskActivityPage)
async def list_task_activity(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> TaskActivityPage:
    """Lê a Atividade da tarefa unindo auditoria e Comentários, do mais recente ao mais antigo."""
    await require_task_board_role(
        session,
        task_id,
        current_user,
        [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER],
    )
    activity = await board_manager.list_task_activity(session, task_id, limit=limit, cursor=cursor)
    return TaskActivityPage(
        items=[TaskActivityItemRead.model_validate(item) for item in activity.items],
        next_cursor=activity.next_cursor,
        has_more=activity.has_more,
    )


# --- Operações de Comentários de Tarefa ---


@boards_router.get("/tasks/{task_id}/comments", response_model=list[TaskCommentRead])
async def list_task_comments(
    task_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> list[TaskCommentRead]:
    """Lista os comentários de uma tarefa em ordem cronológica."""
    await require_task_board_role(
        session,
        task_id,
        current_user,
        [BoardRole.VIEWER, BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER],
    )
    comments = await board_manager.list_task_comments(session, task_id)
    return [TaskCommentRead.from_comment(comment, current_user.id) for comment in comments]


@boards_router.post(
    "/tasks/{task_id}/comments",
    response_model=TaskCommentRead,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def create_task_comment(
    request: Request,
    task_id: uuid.UUID,
    data: TaskCommentCreate,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TaskCommentRead:
    """Escreve um comentário de tarefa."""
    await require_task_board_role(
        session, task_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    comment = await board_manager.create_task_comment(
        session, task_id, data, author_id=current_user.id
    )
    return TaskCommentRead.from_comment(comment, current_user.id)


@boards_router.patch(
    "/tasks/{task_id}/comments/{comment_id}",
    response_model=TaskCommentRead,
)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def update_task_comment(
    request: Request,
    task_id: uuid.UUID,
    comment_id: uuid.UUID,
    data: TaskCommentWrite,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> TaskCommentRead:
    """Edita o comentário do próprio autor."""
    await require_task_board_role(
        session, task_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    comment = await board_manager.update_task_comment(
        session, task_id, comment_id, data, user_id=current_user.id
    )
    return TaskCommentRead.from_comment(comment, current_user.id)


@boards_router.delete(
    "/tasks/{task_id}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("20/minute", key_func=get_user_or_client_address)
async def delete_task_comment(
    request: Request,
    task_id: uuid.UUID,
    comment_id: uuid.UUID,
    current_user: Annotated[User, Depends(current_active_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    """Apaga um comentário: o autor apaga o próprio, `admin/owner` apaga qualquer um."""
    role = await require_task_board_role(
        session, task_id, current_user, [BoardRole.MEMBER, BoardRole.ADMIN, BoardRole.OWNER]
    )
    await board_manager.delete_task_comment(
        session, task_id, comment_id, user_id=current_user.id, role=role
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
