from typing import Annotated

from fastapi import APIRouter, Depends, Request

from backend.domains.markdown.schemas import MarkdownPreviewRead, MarkdownPreviewRequest
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User
from backend.infra.limiter import get_user_or_client_address, limiter
from backend.markdown import render_markdown

markdown_router = APIRouter(prefix="/markdown", tags=["markdown"])


@markdown_router.post("/preview", response_model=MarkdownPreviewRead)
@limiter.limit("300/minute", key_func=get_user_or_client_address)
async def preview_markdown(
    request: Request,
    data: MarkdownPreviewRequest,
    _user: Annotated[User, Depends(current_active_user)],
) -> MarkdownPreviewRead:
    """Renderiza markdown com a mesma sanitização usada na leitura da tarefa."""
    return MarkdownPreviewRead(html=render_markdown(data.text))
