from pydantic import BaseModel, ConfigDict, Field

from backend.domains.configuracoes.models import Tema

SENHA_MINIMA = 8


class PreferenciasRead(BaseModel):
    """Preferências de Configurações de uma conta, com os padrões já aplicados."""

    tema: Tema
    notificar_interacoes: bool
    notificar_badges: bool
    notificar_tarefas: bool

    model_config = ConfigDict(from_attributes=True)


class PreferenciasUpdate(BaseModel):
    """Substitui a linha inteira, então todos os campos são obrigatórios."""

    tema: Tema
    notificar_interacoes: bool
    notificar_badges: bool
    notificar_tarefas: bool

    model_config = ConfigDict(extra="forbid")


class SenhaUpdate(BaseModel):
    senha_atual: str = Field(min_length=1)
    senha_nova: str = Field(min_length=SENHA_MINIMA)

    model_config = ConfigDict(extra="forbid")


class SenhaAlterada(BaseModel):
    """Confirma a troca e avisa que os tokens já emitidos seguem válidos."""

    mensagem: str
    outras_sessoes_validas: bool
    validade_do_token_segundos: int
