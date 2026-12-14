from collections.abc import Sequence
from typing import Any


def coluna_por_status(colunas: Sequence[Any], status: Any) -> Any:
    """Encontra a coluna pelo status em listas de objetos ou de dicionários."""
    for coluna in colunas:
        valor = coluna["status"] if isinstance(coluna, dict) else coluna.status
        if valor == status:
            return coluna
    raise LookupError(f"Coluna com status {status} não encontrada")
