import uuid

from pydantic import BaseModel, ConfigDict


class ConexaoUsuarioRead(BaseModel):
    """Resumo de um participante em uma lista de Conexões."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nome: str | None = None


class ConexoesListRead(BaseModel):
    """Conexões de um participante: quem ele segue, quem o segue e colegas de Projeto."""

    seguindo: list[ConexaoUsuarioRead]
    seguidores: list[ConexaoUsuarioRead]
    colegas: list[ConexaoUsuarioRead]


class ConexaoEstadoRead(BaseModel):
    """Estado do vínculo entre o usuário atual e um participante alvo."""

    usuario: ConexaoUsuarioRead
    seguindo: bool
    me_segue: bool
    colegas: bool
