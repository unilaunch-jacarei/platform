from pydantic import BaseModel, ConfigDict

from backend.domains.presenca.models import EstadoPresenca


class PresencaRead(BaseModel):
    """Presença do próprio usuário: apenas o estado escolhido."""

    estado: EstadoPresenca


class PresencaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: EstadoPresenca
