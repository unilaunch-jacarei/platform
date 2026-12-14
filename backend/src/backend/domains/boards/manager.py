from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import delete, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.domains.boards.dependencies import accessible_board_ids, has_board_role
from backend.domains.boards.mentions import (
    MentionCandidate,
    find_mentions,
    mention_display_name,
)
from backend.domains.boards.models import (
    Board,
    BoardColumn,
    BoardColumnStatus,
    BoardMember,
    BoardRole,
    Task,
    TaskAuditLog,
    TaskComment,
    TaskCommentMention,
    TaskPriority,
    TaskTechnology,
    Technology,
)
from backend.domains.boards.schemas import (
    BoardColumnCreate,
    BoardColumnUpdate,
    BoardCreate,
    BoardMemberCreate,
    BoardMemberUpdate,
    BoardUpdate,
    TaskCommentCreate,
    TaskCommentWrite,
    TaskCreate,
    TaskUpdate,
)
from backend.domains.leads.catalog import normalize_catalog_name
from backend.domains.leads.models import CatalogStatus, InterestArea
from backend.domains.notificacoes.models import NotificacaoTipo
from backend.domains.notificacoes.service import (
    notificar_conversa_de_tarefa,
    notificar_tarefa_atribuida,
    notificar_tarefa_concluida,
)
from backend.domains.social.models import PostEventType
from backend.domains.social.service import create_activity_post
from backend.domains.usuarios.models import User
from backend.error import ConflictError, ForbiddenError, NotFoundError, UnprocessableEntityError
from backend.pagination import decode_cursor, encode_cursor

DEFAULT_BOARD_COLUMNS = [
    ("Backlog", BoardColumnStatus.BACKLOG, 0),
    ("Em refinamento", BoardColumnStatus.REFINEMENT, 1),
    ("A Fazer", BoardColumnStatus.TODO, 2),
    ("Em andamento", BoardColumnStatus.IN_PROGRESS, 3),
    ("Pronto pra testes", BoardColumnStatus.READY_FOR_TESTING, 4),
    ("Em teste", BoardColumnStatus.TESTING, 5),
    ("Concluído", BoardColumnStatus.DONE, 6),
]

_COMMENT_LOAD_OPTIONS = (
    selectinload(TaskComment.author),
    selectinload(TaskComment.parent).selectinload(TaskComment.author),
    selectinload(TaskComment.mentions).selectinload(TaskCommentMention.user),
)

TASK_FIELD_LABELS = {
    "title": "título",
    "description": "descrição",
    "assignee_id": "responsável",
    "area_id": "área",
    "priority": "prioridade",
    "due_date": "prazo",
    "position": "posição",
}

TASK_PRIORITY_LABELS = {
    TaskPriority.LOW: "Baixa",
    TaskPriority.MEDIUM: "Média",
    TaskPriority.HIGH: "Alta",
    TaskPriority.URGENT: "Urgente",
}

AUDIT_VALUE_MAX_LENGTH = 80

ACTIVITY_EXCERPT_LENGTH = 180


@dataclass(frozen=True)
class TaskActivityEntry:
    """Item da Atividade da tarefa: uma mudança de auditoria ou um Comentário de tarefa."""

    id: uuid.UUID
    kind: Literal["change", "comment"]
    created_at: datetime
    description: str
    actor: User | None
    action: str | None = None


@dataclass(frozen=True)
class TaskActivitySlice:
    """Recorte paginado da Atividade da tarefa."""

    items: list[TaskActivityEntry]
    next_cursor: str | None
    has_more: bool


def _activity_excerpt(content: str) -> str:
    """Resume o Comentário em uma linha para a Atividade, sem cortar palavra ao meio."""
    text = " ".join(content.split())
    if len(text) <= ACTIVITY_EXCERPT_LENGTH:
        return text
    cut = text[: ACTIVITY_EXCERPT_LENGTH - 1].rstrip()
    return f"{cut[: cut.rfind(' ') + 1].rstrip()}…" if " " in cut else f"{cut}…"


def _readable_activity(changes: str | None) -> str:
    """Remove da Atividade os trechos técnicos gravados por versões antigas da auditoria."""
    if not changes:
        return "Tarefa alterada"
    raw_prefixes = (
        "Alterado column_id ",
        "Alterado assignee_id ",
        "Alterado due_date ",
        "Alterado priority ",
        "Alterado position ",
        "Alterado title ",
        "Alterado description ",
    )
    parts = [part.strip() for part in changes.split(";") if part.strip()]
    visible = [part for part in parts if not part.startswith(raw_prefixes)]
    return "; ".join(visible) or "Tarefa alterada"


def _format_audit_value(
    field: str,
    value: object,
    assignee_names: dict[uuid.UUID, str],
    area_names: dict[uuid.UUID, str] | None = None,
) -> str:
    """Descreve um valor de campo para o texto da auditoria."""
    if value is None:
        return "vazio"
    if field == "priority":
        return f"'{TASK_PRIORITY_LABELS[TaskPriority(value)]}'"
    if field == "assignee_id":
        return f"'{assignee_names.get(value, str(value))}'"
    if field == "area_id":
        return f"'{(area_names or {}).get(value, str(value))}'"
    text = value.date().isoformat() if isinstance(value, datetime) else str(value)
    if len(text) > AUDIT_VALUE_MAX_LENGTH:
        text = f"{text[: AUDIT_VALUE_MAX_LENGTH - 1]}…"
    return f"'{text}'"


def _format_name_list(names: list[str]) -> str:
    """Descreve a lista de tecnologias da auditoria em ordem alfabética."""
    if not names:
        return "vazio"
    text = ", ".join(sorted(names))
    if len(text) > AUDIT_VALUE_MAX_LENGTH:
        text = f"{text[: AUDIT_VALUE_MAX_LENGTH - 1]}…"
    return f"'{text}'"


class BoardManager:
    """Gerenciador de regras de negócio e operações de persistência
    para Boards, Colunas, Tarefas e Membros.
    """

    async def list(self, session: AsyncSession, user: User | None = None) -> list[Board]:
        """Lista quadros ordenados pela data de criação.

        Sem ``user`` retorna todos os quadros; com ``user``, superusuários veem
        todos e os demais veem apenas quadros em que são donos ou membros.
        """
        query = self._board_query()
        if user is not None and not user.is_superuser:
            query = query.where(Board.id.in_(accessible_board_ids(user)))
        result = await session.scalars(query.order_by(Board.created_at.desc()))
        return list(result)

    async def get(self, session: AsyncSession, board_id: uuid.UUID) -> Board:
        """Obtém um quadro específico pelo ID. Lança NotFoundError se não existir."""
        board = await session.scalar(self._board_query().where(Board.id == board_id))
        if board is None:
            raise NotFoundError("Board não encontrado")
        return board

    async def create(
        self, session: AsyncSession, data: BoardCreate, owner_id: uuid.UUID | None = None
    ) -> Board:
        """Cria um novo quadro no banco, popula as colunas padrão
        e vincula automaticamente o criador como OWNER.
        """
        payload = {
            "title": data.title,
            "description": data.description,
        }
        if owner_id is not None:
            payload["owner_id"] = owner_id

        board = Board(**payload)
        session.add(board)
        await session.flush()

        # Popula as colunas padrão do Kanban
        default_columns = [
            BoardColumn(board_id=board.id, name=name, status=status, position=pos)
            for name, status, pos in DEFAULT_BOARD_COLUMNS
        ]
        session.add_all(default_columns)

        # Vincula o criador automaticamente como membro OWNER
        if owner_id is not None:
            owner_member = BoardMember(board_id=board.id, user_id=owner_id, role=BoardRole.OWNER)
            session.add(owner_member)

        await session.commit()
        return await self.get(session, board.id)

    async def update(self, session: AsyncSession, board_id: uuid.UUID, data: BoardUpdate) -> Board:
        """Atualiza parcialmente as informações de um quadro."""
        board = await self.get(session, board_id)
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(board, key, value)

        await session.commit()
        return await self.get(session, board.id)

    async def delete(self, session: AsyncSession, board_id: uuid.UUID) -> None:
        """Remove um quadro do banco de dados."""
        board = await self.get(session, board_id)
        await session.delete(board)
        await session.commit()

    # --- Operações de Colunas ---

    async def create_column(self, session: AsyncSession, data: BoardColumnCreate) -> BoardColumn:
        """Adiciona uma nova coluna a um quadro garantindo a existência do Board pai."""
        await self.get(session, data.board_id)
        column = BoardColumn(**data.model_dump())
        session.add(column)
        await session.commit()

        reloaded = await session.scalar(
            select(BoardColumn)
            .where(BoardColumn.id == column.id)
            .options(
                selectinload(BoardColumn.tasks).selectinload(Task.area),
                selectinload(BoardColumn.tasks).selectinload(Task.technologies),
            )
        )
        if reloaded is None:
            raise RuntimeError("Coluna criada não pôde ser recarregada")
        return reloaded

    async def update_column(
        self,
        session: AsyncSession,
        column_id: uuid.UUID,
        data: BoardColumnUpdate,
        user_id: uuid.UUID | None = None,
    ) -> BoardColumn:
        """Atualiza as propriedades de uma coluna existente."""
        column = await session.scalar(
            select(BoardColumn)
            .where(BoardColumn.id == column_id)
            .options(
                selectinload(BoardColumn.tasks).selectinload(Task.area),
                selectinload(BoardColumn.tasks).selectinload(Task.technologies),
            )
        )
        if column is None:
            raise NotFoundError("Coluna não encontrada")

        update_data = data.model_dump(exclude_unset=True)
        previous_status = column.status
        for key, value in update_data.items():
            setattr(column, key, value)

        new_status = update_data.get("status")
        concluidas: list[uuid.UUID] = []
        if new_status is not None and new_status != previous_status:
            if new_status == BoardColumnStatus.DONE:
                concluidas = [task.id for task in column.tasks if task.completed_at is None]
                await session.execute(
                    update(Task)
                    .where(Task.column_id == column.id, Task.completed_at.is_(None))
                    .values(completed_at=datetime.now(UTC))
                )
            else:
                await session.execute(
                    update(Task).where(Task.column_id == column.id).values(completed_at=None)
                )

        if user_id is not None and concluidas:
            recipients = await self._board_owners_and_admins(session, column.board_id)
            for task_id in concluidas:
                await notificar_tarefa_concluida(
                    session,
                    task_id=task_id,
                    board_id=column.board_id,
                    recipients=recipients,
                    actor_id=user_id,
                )

        await session.commit()
        reloaded = await session.scalar(
            select(BoardColumn)
            .where(BoardColumn.id == column_id)
            .options(
                selectinload(BoardColumn.tasks).selectinload(Task.area),
                selectinload(BoardColumn.tasks).selectinload(Task.technologies),
            )
        )
        if reloaded is None:
            raise NotFoundError("Coluna não encontrada")
        return reloaded

    async def delete_column(self, session: AsyncSession, column_id: uuid.UUID) -> None:
        """Deleta uma coluna e suas tarefas associadas."""
        column = await session.scalar(select(BoardColumn).where(BoardColumn.id == column_id))
        if column is None:
            raise NotFoundError("Coluna não encontrada")
        await session.delete(column)
        await session.commit()

    # --- Operações de Tarefas e Auditoria ---

    async def create_task(
        self, session: AsyncSession, data: TaskCreate, user_id: uuid.UUID
    ) -> Task:
        """Cria uma tarefa dentro de uma coluna válida e registra auditoria."""
        column = await session.scalar(select(BoardColumn).where(BoardColumn.id == data.column_id))
        if column is None:
            raise NotFoundError("Coluna de destino não encontrada")
        area = await self._resolve_area(session, data.area_id)
        technologies = await self._resolve_technologies(session, data.technology_ids)

        payload = data.model_dump(exclude={"area_id", "technology_ids"})
        task = Task(
            **payload,
            area_id=area.id if area is not None else None,
            moved_at=datetime.now(UTC),
        )
        if column.status == BoardColumnStatus.DONE:
            task.completed_at = datetime.now(UTC)
        session.add(task)
        await session.flush()
        session.add_all(
            TaskTechnology(task_id=task.id, technology_id=technology.id)
            for technology in technologies
        )

        # Cria registro de auditoria imutável (CREATED)
        audit = TaskAuditLog(
            task_id=task.id,
            task_title=task.title,
            user_id=user_id,
            action="CREATED",
            changes=f"Tarefa criada na coluna {column.name}",
        )
        session.add(audit)

        if task.assignee_id is not None:
            await notificar_tarefa_atribuida(
                session,
                task_id=task.id,
                board_id=column.board_id,
                recipient_id=task.assignee_id,
                actor_id=user_id,
            )

        if column.status == BoardColumnStatus.DONE:
            await notificar_tarefa_concluida(
                session,
                task_id=task.id,
                board_id=column.board_id,
                recipients=await self._board_owners_and_admins(session, column.board_id),
                actor_id=user_id,
            )

        await session.commit()
        return await self.get_task(session, task.id)

    async def update_task(
        self, session: AsyncSession, task_id: uuid.UUID, data: TaskUpdate, user_id: uuid.UUID
    ) -> Task:
        """Atualiza dados do card/tarefa, incluindo troca de coluna, e registra auditoria."""
        task = await session.scalar(select(Task).where(Task.id == task_id))
        if task is None:
            raise NotFoundError("Tarefa não encontrada")

        board_row = (
            await session.execute(
                select(BoardColumn.board_id, Board.owner_id)
                .join(Board, Board.id == BoardColumn.board_id)
                .where(BoardColumn.id == task.column_id)
            )
        ).first()
        board_id = board_row.board_id if board_row else None
        board_owner_id = board_row.owner_id if board_row else None
        previous_assignee_id = task.assignee_id
        previous_area_id = task.area_id
        previous_technology_ids = list(
            await session.scalars(
                select(TaskTechnology.technology_id).where(TaskTechnology.task_id == task_id)
            )
        )
        update_data = data.model_dump(exclude_unset=True)
        resolved_technologies: list[Technology] | None = None
        if "area_id" in update_data and update_data["area_id"] is not None:
            await self._resolve_area(session, update_data["area_id"])
        if "technology_ids" in update_data:
            resolved_technologies = await self._resolve_technologies(
                session, update_data.pop("technology_ids")
            )
        changes_list: list[str] = []
        completed_board_id: uuid.UUID | None = None
        entra_em_andamento = False

        if "column_id" in update_data:
            target_column = await session.scalar(
                select(BoardColumn).where(BoardColumn.id == update_data.pop("column_id"))
            )
            if target_column is None:
                raise NotFoundError("Coluna de destino não encontrada")
            source_column = await session.scalar(
                select(BoardColumn)
                .join(Task, Task.column_id == BoardColumn.id)
                .where(Task.id == task_id)
            )
            if source_column is None:
                raise NotFoundError("Tarefa não encontrada")
            if source_column.board_id != target_column.board_id:
                raise ConflictError("Não é permitido mover uma tarefa entre quadros diferentes")
            if source_column.id != target_column.id:
                if (
                    source_column.status != BoardColumnStatus.DONE
                    and target_column.status == BoardColumnStatus.DONE
                ):
                    completed_board_id = target_column.board_id
                    update_data["completed_at"] = datetime.now(UTC)
                elif (
                    source_column.status == BoardColumnStatus.DONE
                    and target_column.status != BoardColumnStatus.DONE
                ):
                    update_data["completed_at"] = None
                task.column_id = target_column.id
                task.moved_at = datetime.now(UTC)
                changes_list.append(f"Movida para coluna {target_column.name}")
                entra_em_andamento = target_column.status == BoardColumnStatus.IN_PROGRESS and (
                    source_column.status
                    in (
                        BoardColumnStatus.BACKLOG,
                        BoardColumnStatus.REFINEMENT,
                        BoardColumnStatus.TODO,
                    )
                )

        assignee_names = await self._display_names(
            session, {previous_assignee_id, update_data.get("assignee_id")}
        )
        area_names = await self._area_names(session, {previous_area_id, update_data.get("area_id")})

        for key, value in update_data.items():
            if key == "completed_at":
                setattr(task, key, value)
            elif getattr(task, key) != value:
                changes_list.append(
                    f"Alterado {TASK_FIELD_LABELS[key]} de "
                    f"{_format_audit_value(key, getattr(task, key), assignee_names, area_names)} "
                    f"para {_format_audit_value(key, value, assignee_names, area_names)}"
                )
                setattr(task, key, value)

        if resolved_technologies is not None:
            new_technology_ids = [technology.id for technology in resolved_technologies]
            old_set = set(previous_technology_ids)
            new_set = set(new_technology_ids)
            if old_set != new_set:
                technology_names = await self._technology_names(session, old_set | new_set)
                old_names = [technology_names[item_id] for item_id in old_set]
                new_names = [technology.name for technology in resolved_technologies]
                changes_list.append(
                    f"Alterado tecnologias de {_format_name_list(old_names)} para "
                    f"{_format_name_list(new_names)}"
                )
                removed = old_set - new_set
                if removed:
                    await session.execute(
                        delete(TaskTechnology).where(
                            TaskTechnology.task_id == task.id,
                            TaskTechnology.technology_id.in_(removed),
                        )
                    )
                session.add_all(
                    TaskTechnology(task_id=task.id, technology_id=technology_id)
                    for technology_id in new_technology_ids
                    if technology_id not in old_set
                )

        if (
            entra_em_andamento
            and task.assignee_id is None
            and board_id is not None
            and await self._is_assignable_board_member(session, board_id, board_owner_id, user_id)
        ):
            task.assignee_id = user_id
            changes_list.append("Responsável definido automaticamente")

        if changes_list:
            audit = TaskAuditLog(
                task_id=task.id,
                task_title=task.title,
                user_id=user_id,
                action="UPDATED",
                changes="; ".join(changes_list),
            )
            session.add(audit)

        if completed_board_id is not None:
            await create_activity_post(
                session,
                event_type=PostEventType.TASK,
                event_id=task.id,
                user_id=user_id,
                content=f"Concluiu a tarefa “{task.title}”.",
                project_id=completed_board_id,
            )
            await notificar_tarefa_concluida(
                session,
                task_id=task.id,
                board_id=completed_board_id,
                recipients=await self._board_owners_and_admins(session, completed_board_id),
                actor_id=user_id,
            )

        new_assignee_id = update_data.get("assignee_id")
        if (
            new_assignee_id is not None
            and new_assignee_id != previous_assignee_id
            and board_id is not None
        ):
            await notificar_tarefa_atribuida(
                session,
                task_id=task.id,
                board_id=board_id,
                recipient_id=new_assignee_id,
                actor_id=user_id,
            )

        await session.commit()
        return await self.get_task(session, task.id)

    @staticmethod
    async def _is_assignable_board_member(
        session: AsyncSession,
        board_id: uuid.UUID,
        board_owner_id: uuid.UUID | None,
        user_id: uuid.UUID,
    ) -> bool:
        """Indica se quem age é dono ou membro com permissão de trabalho no Quadro."""
        if board_owner_id == user_id:
            return True
        role = await session.scalar(
            select(BoardMember.role).where(
                BoardMember.board_id == board_id, BoardMember.user_id == user_id
            )
        )
        return role is not None and has_board_role(BoardRole(role), BoardRole.MEMBER)

    @staticmethod
    async def _display_names(
        session: AsyncSession, user_ids: set[uuid.UUID | None]
    ) -> dict[uuid.UUID, str]:
        """Resolve pessoas citadas na auditoria para Nome ou e-mail público."""
        ids = {user_id for user_id in user_ids if user_id is not None}
        if not ids:
            return {}
        rows = await session.execute(select(User.id, User.nome, User.email).where(User.id.in_(ids)))
        return {row.id: row.nome or row.email for row in rows}

    @staticmethod
    async def _board_owners_and_admins(
        session: AsyncSession, board_id: uuid.UUID
    ) -> set[uuid.UUID]:
        """Destinatários da conclusão de tarefa: dono e administradores do quadro."""
        owner_id = await session.scalar(select(Board.owner_id).where(Board.id == board_id))
        recipients = set(
            await session.scalars(
                select(BoardMember.user_id).where(
                    BoardMember.board_id == board_id,
                    BoardMember.role.in_((BoardRole.OWNER, BoardRole.ADMIN)),
                )
            )
        )
        if owner_id is not None:
            recipients.add(owner_id)
        return recipients

    async def delete_task(
        self, session: AsyncSession, task_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        """Remove um card do quadro preservando o histórico de auditoria."""
        task = await session.scalar(select(Task).where(Task.id == task_id))
        if task is None:
            raise NotFoundError("Tarefa não encontrada")

        # Desvincula os logs existentes antes de remover a tarefa para que o
        # histórico sobreviva em bancos que aplicam as foreign keys em cascata.
        await session.execute(
            update(TaskAuditLog).where(TaskAuditLog.task_id == task.id).values(task_id=None)
        )
        comment_ids = select(TaskComment.id).where(TaskComment.task_id == task.id)
        await session.execute(
            delete(TaskCommentMention).where(TaskCommentMention.comment_id.in_(comment_ids))
        )
        await session.execute(delete(TaskComment).where(TaskComment.task_id == task.id))
        await session.execute(delete(TaskTechnology).where(TaskTechnology.task_id == task.id))

        audit = TaskAuditLog(
            task_id=None,
            task_title=task.title,
            user_id=user_id,
            action="DELETED",
            changes=f"Tarefa '{task.title}' removida",
        )
        session.add(audit)
        await session.flush()

        await session.delete(task)
        await session.commit()

    async def get_task(self, session: AsyncSession, task_id: uuid.UUID) -> Task:
        """Carrega a tarefa do detalhe com coluna e responsável já resolvidos."""
        task = await session.scalar(
            select(Task)
            .where(Task.id == task_id)
            .options(
                selectinload(Task.column),
                selectinload(Task.assignee),
                selectinload(Task.area),
                selectinload(Task.technologies),
            )
            .execution_options(populate_existing=True)
        )
        if task is None:
            raise NotFoundError("Tarefa não encontrada")
        return task

    async def list_task_audit_logs(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> list[TaskAuditLog]:
        """Lista o histórico de auditoria imutável de uma tarefa."""
        stmt = (
            select(TaskAuditLog)
            .where(TaskAuditLog.task_id == task_id)
            .options(selectinload(TaskAuditLog.user))
            .order_by(TaskAuditLog.created_at.desc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def list_task_activity(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        *,
        limit: int,
        cursor: str | None = None,
    ) -> TaskActivitySlice:
        """Une a auditoria da tarefa aos Comentários de tarefa, do mais recente ao mais antigo.

        As duas origens têm tabelas próprias, então cada uma é lida já filtrada pelo
        cursor e limitada a ``limit + 1``; a junção e o corte final são feitos aqui.
        """
        cursor_position = decode_cursor(cursor) if cursor is not None else None

        audit_stmt = select(TaskAuditLog).where(TaskAuditLog.task_id == task_id)
        comment_stmt = select(TaskComment).where(TaskComment.task_id == task_id)
        if cursor_position is not None:
            audit_stmt = audit_stmt.where(
                tuple_(TaskAuditLog.created_at, TaskAuditLog.id) < cursor_position
            )
            comment_stmt = comment_stmt.where(
                tuple_(TaskComment.created_at, TaskComment.id) < cursor_position
            )

        audit_stmt = (
            audit_stmt.options(selectinload(TaskAuditLog.user))
            .order_by(TaskAuditLog.created_at.desc(), TaskAuditLog.id.desc())
            .limit(limit + 1)
        )
        comment_stmt = (
            comment_stmt.options(selectinload(TaskComment.author))
            .order_by(TaskComment.created_at.desc(), TaskComment.id.desc())
            .limit(limit + 1)
        )

        logs = list(await session.scalars(audit_stmt))
        comments = list(await session.scalars(comment_stmt))

        entries = [
            TaskActivityEntry(
                id=log.id,
                kind="change",
                created_at=log.created_at,
                description=_readable_activity(log.changes),
                actor=log.user,
                action=log.action,
            )
            for log in logs
        ] + [
            TaskActivityEntry(
                id=comment.id,
                kind="comment",
                created_at=comment.created_at,
                description=_activity_excerpt(comment.content),
                actor=comment.author,
            )
            for comment in comments
        ]
        entries.sort(key=lambda entry: (entry.created_at, entry.id), reverse=True)

        has_more = len(entries) > limit
        page = entries[:limit]
        next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if has_more and page else None
        return TaskActivitySlice(items=page, next_cursor=next_cursor, has_more=has_more)

    # --- Comentários de Tarefa ---

    async def list_task_comments(
        self, session: AsyncSession, task_id: uuid.UUID
    ) -> list[TaskComment]:
        """Lista os comentários da tarefa em ordem cronológica, com Autor e menções."""
        stmt = (
            select(TaskComment)
            .where(TaskComment.task_id == task_id)
            .options(*_COMMENT_LOAD_OPTIONS)
            .order_by(TaskComment.created_at.asc(), TaskComment.id.asc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def get_task_comment(
        self, session: AsyncSession, task_id: uuid.UUID, comment_id: uuid.UUID
    ) -> TaskComment:
        """Carrega um comentário da tarefa já com Autor, resposta e menções resolvidos."""
        comment = await session.scalar(
            select(TaskComment)
            .where(TaskComment.id == comment_id, TaskComment.task_id == task_id)
            .options(*_COMMENT_LOAD_OPTIONS)
        )
        if comment is None:
            raise NotFoundError("Comentário não encontrado")
        return comment

    async def mention_candidates(
        self, session: AsyncSession, board_id: uuid.UUID
    ) -> list[MentionCandidate]:
        """Lista quem pode ser mencionado: os membros do Quadro e o dono dele."""
        board = await session.scalar(select(Board).where(Board.id == board_id))
        if board is None:
            return []

        members = await session.scalars(
            select(BoardMember)
            .where(BoardMember.board_id == board_id)
            .options(selectinload(BoardMember.user))
            .order_by(BoardMember.created_at.asc())
        )
        users = [member.user for member in members if member.user is not None]
        if board.owner_id not in {user.id for user in users}:
            owner = await session.scalar(select(User).where(User.id == board.owner_id))
            if owner is not None:
                users.append(owner)

        return [
            MentionCandidate(user_id=user.id, name=mention_display_name(user.nome, user.email))
            for user in users
        ]

    async def create_task_comment(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        data: TaskCommentCreate,
        author_id: uuid.UUID,
    ) -> TaskComment:
        """Cria um comentário de topo ou uma resposta de um nível."""
        board_id = await self._task_board_id(session, task_id)
        if board_id is None:
            raise NotFoundError("Tarefa não encontrada")

        if data.parent_id is not None:
            parent = await session.scalar(
                select(TaskComment).where(
                    TaskComment.id == data.parent_id, TaskComment.task_id == task_id
                )
            )
            if parent is None:
                raise NotFoundError("Comentário não encontrado")
            if parent.parent_id is not None:
                raise UnprocessableEntityError("Não é possível responder a uma resposta")

        comment = TaskComment(task_id=task_id, author_id=author_id, **data.model_dump())
        session.add(comment)
        await session.flush()
        mentioned = await self._sync_mentions(session, comment, board_id)
        await self._notificar_conversa(session, comment, board_id, mentioned)
        await session.commit()
        return await self.get_task_comment(session, task_id, comment.id)

    async def update_task_comment(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        comment_id: uuid.UUID,
        data: TaskCommentWrite,
        user_id: uuid.UUID,
    ) -> TaskComment:
        """Edita o comentário do próprio Autor e registra o instante da edição."""
        comment = await self.get_task_comment(session, task_id, comment_id)
        if comment.author_id != user_id:
            raise ForbiddenError("Só o autor pode editar este comentário")

        comment.content = data.content
        comment.edited_at = datetime.now(UTC)
        board_id = await self._task_board_id(session, task_id)
        if board_id is not None:
            await self._sync_mentions(session, comment, board_id)
        await session.commit()
        session.expire(comment)
        return await self.get_task_comment(session, task_id, comment_id)

    async def delete_task_comment(
        self,
        session: AsyncSession,
        task_id: uuid.UUID,
        comment_id: uuid.UUID,
        user_id: uuid.UUID,
        role: BoardRole,
    ) -> None:
        """Apaga o comentário do próprio Autor, ou qualquer um para `admin/owner`."""
        comment = await session.scalar(
            select(TaskComment).where(TaskComment.id == comment_id, TaskComment.task_id == task_id)
        )
        if comment is None:
            raise NotFoundError("Comentário não encontrado")
        if comment.author_id != user_id and not has_board_role(role, BoardRole.ADMIN):
            raise ForbiddenError("Você só pode apagar os seus comentários")

        # As respostas saem aqui porque o SQLite não aplica a FK em cascata.
        reply_ids = select(TaskComment.id).where(TaskComment.parent_id == comment.id)
        await session.execute(
            delete(TaskCommentMention).where(TaskCommentMention.comment_id.in_(reply_ids))
        )
        await session.execute(
            delete(TaskCommentMention).where(TaskCommentMention.comment_id == comment.id)
        )
        await session.execute(delete(TaskComment).where(TaskComment.parent_id == comment.id))
        await session.delete(comment)
        await session.commit()

    async def _task_board_id(self, session: AsyncSession, task_id: uuid.UUID) -> uuid.UUID | None:
        """Resolve o Quadro da tarefa, que define quem pode ser mencionado."""
        return await session.scalar(
            select(BoardColumn.board_id)
            .join(Task, Task.column_id == BoardColumn.id)
            .where(Task.id == task_id)
        )

    async def _sync_mentions(
        self, session: AsyncSession, comment: TaskComment, board_id: uuid.UUID
    ) -> list[uuid.UUID]:
        """Regrava os vínculos de menção a partir do texto atual do comentário."""
        candidates = await self.mention_candidates(session, board_id)
        mentioned = find_mentions(comment.content, candidates)
        await session.execute(
            delete(TaskCommentMention).where(TaskCommentMention.comment_id == comment.id)
        )
        session.add_all(
            TaskCommentMention(comment_id=comment.id, user_id=user_id) for user_id in mentioned
        )
        return mentioned

    async def _notificar_conversa(
        self,
        session: AsyncSession,
        comment: TaskComment,
        board_id: uuid.UUID,
        mentioned: list[uuid.UUID],
    ) -> None:
        """Notifica cada destinatário uma vez: menção vence resposta, que vence comentário."""
        destinatarios: dict[uuid.UUID, NotificacaoTipo] = {
            user_id: NotificacaoTipo.TASK_MENTION for user_id in mentioned
        }

        if comment.parent_id is not None:
            parent_author_id = await session.scalar(
                select(TaskComment.author_id).where(TaskComment.id == comment.parent_id)
            )
            if parent_author_id is not None:
                destinatarios.setdefault(parent_author_id, NotificacaoTipo.TASK_REPLY)
        else:
            assignee_id = await session.scalar(
                select(Task.assignee_id).where(Task.id == comment.task_id)
            )
            creator_id = await session.scalar(
                select(TaskAuditLog.user_id)
                .where(
                    TaskAuditLog.task_id == comment.task_id,
                    TaskAuditLog.action == "CREATED",
                )
                .order_by(TaskAuditLog.created_at.asc())
                .limit(1)
            )
            for user_id in (assignee_id, creator_id):
                if user_id is not None:
                    destinatarios.setdefault(user_id, NotificacaoTipo.TASK_COMMENT)

        por_tipo: dict[NotificacaoTipo, list[uuid.UUID]] = {}
        for user_id, tipo in destinatarios.items():
            por_tipo.setdefault(tipo, []).append(user_id)

        for tipo, recipients in por_tipo.items():
            await notificar_conversa_de_tarefa(
                session,
                tipo=tipo,
                task_id=comment.task_id,
                board_id=board_id,
                comment_id=comment.id,
                recipients=recipients,
                actor_id=comment.author_id,
            )

    # --- Operações de Membros ---

    async def list_members(self, session: AsyncSession, board_id: uuid.UUID) -> list[BoardMember]:
        """Lista todos os membros associados a um determinado quadro."""
        await self.get(session, board_id)
        stmt = (
            select(BoardMember)
            .where(BoardMember.board_id == board_id)
            .options(selectinload(BoardMember.user))
            .order_by(BoardMember.created_at.asc())
        )
        result = await session.scalars(stmt)
        return list(result)

    async def add_member(
        self, session: AsyncSession, board_id: uuid.UUID, data: BoardMemberCreate
    ) -> BoardMember:
        """Adiciona um novo membro a um quadro existente."""
        await self.get(session, board_id)

        user = await session.scalar(select(User).where(User.id == data.user_id))
        if user is None:
            raise NotFoundError("Usuário não encontrado")

        existing = await session.scalar(
            select(BoardMember).where(
                BoardMember.board_id == board_id, BoardMember.user_id == data.user_id
            )
        )
        if existing is not None:
            raise ConflictError("Usuário já é membro deste quadro")

        member = BoardMember(board_id=board_id, user_id=data.user_id, role=data.role)
        session.add(member)
        await session.commit()

        reloaded = await session.scalar(
            select(BoardMember)
            .where(BoardMember.id == member.id)
            .options(selectinload(BoardMember.user))
        )
        if reloaded is None:
            raise RuntimeError("Membro criado não pôde ser recarregado")
        return reloaded

    async def update_member_role(
        self,
        session: AsyncSession,
        board_id: uuid.UUID,
        user_id: uuid.UUID,
        data: BoardMemberUpdate,
    ) -> BoardMember:
        """Altera a função/papel de um membro no quadro."""
        member = await session.scalar(
            select(BoardMember)
            .where(BoardMember.board_id == board_id, BoardMember.user_id == user_id)
            .options(selectinload(BoardMember.user))
        )
        if member is None:
            raise NotFoundError("Membro não encontrado neste quadro")

        member.role = data.role
        await session.commit()

        reloaded = await session.scalar(
            select(BoardMember)
            .where(BoardMember.id == member.id)
            .options(selectinload(BoardMember.user))
        )
        if reloaded is None:
            raise NotFoundError("Membro não encontrado")
        return reloaded

    async def remove_member(
        self, session: AsyncSession, board_id: uuid.UUID, user_id: uuid.UUID
    ) -> None:
        """Remove a associação de um membro com um quadro."""
        member = await session.scalar(
            select(BoardMember).where(
                BoardMember.board_id == board_id, BoardMember.user_id == user_id
            )
        )
        if member is None:
            raise NotFoundError("Membro não encontrado neste quadro")

        await session.delete(member)
        await session.commit()

    async def search_technologies(
        self, session: AsyncSession, query: str, limit: int
    ) -> list[Technology]:
        """Busca Tecnologias aprovadas pelo nome normalizado para o formulário."""
        normalized = normalize_catalog_name(query)
        if not normalized:
            return []
        result = await session.scalars(
            select(Technology)
            .where(
                Technology.status == CatalogStatus.APPROVED,
                Technology.normalized_name.contains(normalized),
            )
            .order_by(Technology.name, Technology.id)
            .limit(limit)
        )
        return list(result)

    async def list_technologies(
        self,
        session: AsyncSession,
        catalog_status: CatalogStatus | None,
        limit: int,
        offset: int,
    ) -> list[Technology]:
        """Lista Tecnologias do catálogo administrativo filtrando por status."""
        query = select(Technology)
        if catalog_status is not None:
            query = query.where(Technology.status == catalog_status)
        result = await session.scalars(
            query.order_by(Technology.created_at, Technology.id).offset(offset).limit(limit)
        )
        return list(result)

    async def approve_technology(
        self, session: AsyncSession, item_id: uuid.UUID, reviewer_id: uuid.UUID
    ) -> Technology:
        """Aprova uma Tecnologia pendente registrando a revisão."""
        technology = await session.get(Technology, item_id)
        if technology is None:
            raise NotFoundError("Tecnologia não encontrada")
        if technology.status != CatalogStatus.PENDING:
            raise ConflictError("Tecnologia não está pendente")
        technology.status = CatalogStatus.APPROVED
        technology.reviewed_by_id = reviewer_id
        technology.reviewed_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(technology)
        return technology

    async def merge_technology(
        self,
        session: AsyncSession,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
        reviewer_id: uuid.UUID,
    ) -> Technology:
        """Mescla uma Tecnologia em outra transferindo os vínculos das Tarefas."""
        if source_id == target_id:
            raise ConflictError("Uma Tecnologia não pode ser mesclada nela mesma")
        technologies = list(
            await session.scalars(
                select(Technology).where(Technology.id.in_([source_id, target_id]))
            )
        )
        by_id = {technology.id: technology for technology in technologies}
        source = by_id.get(source_id)
        target = by_id.get(target_id)
        if source is None or target is None:
            raise NotFoundError("Tecnologia de origem ou destino não encontrada")
        if source.status == CatalogStatus.MERGED:
            raise ConflictError("Tecnologia de origem já foi mesclada")
        if target.status != CatalogStatus.APPROVED:
            raise ConflictError("Tecnologia de destino deve estar aprovada")

        tarefas_com_destino = select(TaskTechnology.task_id).where(
            TaskTechnology.technology_id == target.id
        )
        await session.execute(
            delete(TaskTechnology).where(
                TaskTechnology.technology_id == source.id,
                TaskTechnology.task_id.in_(tarefas_com_destino),
            )
        )
        await session.execute(
            update(TaskTechnology)
            .where(TaskTechnology.technology_id == source.id)
            .values(technology_id=target.id)
        )
        source.status = CatalogStatus.MERGED
        source.merged_into_id = target.id
        source.reviewed_by_id = reviewer_id
        source.reviewed_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(source)
        return source

    @staticmethod
    async def _resolve_area(
        session: AsyncSession, area_id: uuid.UUID | None
    ) -> InterestArea | None:
        if area_id is None:
            return None
        area = await session.scalar(
            select(InterestArea).where(InterestArea.id == area_id, InterestArea.active.is_(True))
        )
        if area is None:
            raise UnprocessableEntityError("A área selecionada não existe ou está inativa.")
        return area

    @staticmethod
    async def _resolve_technologies(
        session: AsyncSession, technology_ids: list[uuid.UUID]
    ) -> list[Technology]:
        if not technology_ids:
            return []
        technologies = list(
            await session.scalars(select(Technology).where(Technology.id.in_(technology_ids)))
        )
        by_id = {technology.id: technology for technology in technologies}
        if any(technology_id not in by_id for technology_id in technology_ids):
            raise UnprocessableEntityError("Uma ou mais tecnologias não existem.")
        if any(technology.status != CatalogStatus.APPROVED for technology in technologies):
            raise UnprocessableEntityError("Uma ou mais tecnologias não estão aprovadas.")
        return [by_id[technology_id] for technology_id in technology_ids]

    @staticmethod
    async def _area_names(
        session: AsyncSession, area_ids: set[uuid.UUID | None]
    ) -> dict[uuid.UUID, str]:
        ids = {area_id for area_id in area_ids if area_id is not None}
        if not ids:
            return {}
        rows = await session.execute(
            select(InterestArea.id, InterestArea.name).where(InterestArea.id.in_(ids))
        )
        return {row.id: row.name for row in rows}

    @staticmethod
    async def _technology_names(
        session: AsyncSession, technology_ids: set[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        if not technology_ids:
            return {}
        rows = await session.execute(
            select(Technology.id, Technology.name).where(Technology.id.in_(technology_ids))
        )
        return {row.id: row.name for row in rows}

    def _board_query(self):
        """Query padrão para listagem e obtenção de Boards com eager
        loading das colunas, tarefas, classificação e membros.
        """
        return select(Board).options(
            selectinload(Board.columns).selectinload(BoardColumn.tasks).selectinload(Task.area),
            selectinload(Board.columns)
            .selectinload(BoardColumn.tasks)
            .selectinload(Task.technologies),
            selectinload(Board.members).selectinload(BoardMember.user),
        )


board_manager = BoardManager()
