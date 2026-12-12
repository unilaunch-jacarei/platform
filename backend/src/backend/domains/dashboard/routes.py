from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.domains.dashboard.manager import dashboard_manager
from backend.domains.dashboard.schemas import DashboardRead
from backend.domains.usuarios.auth import current_active_user
from backend.domains.usuarios.models import User

dashboard_router = APIRouter(prefix="/dashboard", tags=["dashboard"])

CurrentUser = Annotated[User, Depends(current_active_user)]
DatabaseSession = Annotated[AsyncSession, Depends(get_db)]
RecentLimit = Annotated[int, Query(ge=1, le=50, description="Itens da atividade recente")]
BadgesLimit = Annotated[int, Query(ge=1, le=20, description="Conquistas recentes")]


@dashboard_router.get("", response_model=DashboardRead)
async def get_dashboard(
    current_user: CurrentUser,
    session: DatabaseSession,
    recent_limit: RecentLimit = 10,
    badges_limit: BadgesLimit = 4,
) -> DashboardRead:
    """Entrega os indicadores do Dashboard do usuário autenticado."""
    return DashboardRead(
        summary=await dashboard_manager.summary(session, current_user),
        weekly_activity=await dashboard_manager.weekly_activity(session, current_user),
        recent_activity=await dashboard_manager.recent_activity(
            session, current_user, limit=recent_limit
        ),
        recent_badges=await dashboard_manager.recent_badges(
            session, current_user, limit=badges_limit
        ),
    )
