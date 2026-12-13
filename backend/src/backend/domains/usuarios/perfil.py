import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.domains.leads.models import AcademicCourse, CatalogStatus
from backend.domains.usuarios.models import User
from backend.domains.usuarios.schemas import (
    ImagemDePerfilRead,
    PerfilCursoRead,
    PerfilRead,
    PerfilUpdate,
)
from backend.error import UnprocessableEntityError


class PerfilManager:
    """Lê e atualiza os dados acadêmicos da conta autenticada."""

    async def read(self, session: AsyncSession, user: User) -> PerfilRead:
        curso = await self._course(session, user.curso_id)
        return PerfilRead(
            id=user.id,
            nome=user.nome,
            email=user.email,
            curso=curso,
            semestre=user.semestre,
            bio=user.bio,
            imagem=(
                ImagemDePerfilRead(
                    versao=str(user.imagem_id),
                    atualizado_em=user.imagem_atualizada_em,
                )
                if user.imagem_id is not None
                else None
            ),
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    async def update(self, session: AsyncSession, user: User, payload: PerfilUpdate) -> PerfilRead:
        changes = payload.model_dump(exclude_unset=True)
        if "nome" in changes:
            if changes["nome"] is None:
                raise UnprocessableEntityError("O nome é obrigatório")
            changes["nome"] = changes["nome"].strip()
            if not changes["nome"]:
                raise UnprocessableEntityError("O nome é obrigatório")
            if len(changes["nome"]) > 255:
                raise UnprocessableEntityError("O nome deve ter no máximo 255 caracteres")
        if (
            changes.get("curso_id") is not None
            and (await self._approved_course(session, changes["curso_id"])) is None
        ):
            raise UnprocessableEntityError("Curso não encontrado no catálogo aprovado")
        if changes.get("semestre") is not None and not 1 <= changes["semestre"] <= 12:
            raise UnprocessableEntityError("O semestre deve estar entre 1 e 12")
        if changes.get("bio") is not None and len(changes["bio"]) > 500:
            raise UnprocessableEntityError("A bio deve ter no máximo 500 caracteres")
        for field, value in changes.items():
            setattr(user, field, value)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        return await self.read(session, user)

    async def _course(
        self, session: AsyncSession, course_id: uuid.UUID | None
    ) -> PerfilCursoRead | None:
        if course_id is None:
            return None
        name = await session.scalar(
            select(AcademicCourse.name).where(AcademicCourse.id == course_id)
        )
        if name is None:
            return None
        return PerfilCursoRead(id=course_id, nome=name)

    async def _approved_course(
        self, session: AsyncSession, course_id: uuid.UUID
    ) -> uuid.UUID | None:
        return await session.scalar(
            select(AcademicCourse.id).where(
                AcademicCourse.id == course_id,
                AcademicCourse.status == CatalogStatus.APPROVED,
            )
        )


perfil_manager = PerfilManager()
