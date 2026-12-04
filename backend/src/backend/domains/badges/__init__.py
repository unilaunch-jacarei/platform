from backend.domains.badges.manager import BadgeManager, badge_manager
from backend.domains.badges.models import (
    Badge,
    BadgeCriteriaType,
    BadgeGrantType,
    UserBadge,
)
from backend.domains.badges.routes import badges_router
from backend.domains.badges.schemas import (
    AwardBadgeRequest,
    BadgeCreate,
    BadgeRead,
    BadgeUpdate,
    UserBadgeRead,
)

__all__ = [
    "Badge",
    "BadgeCriteriaType",
    "BadgeGrantType",
    "UserBadge",
    "AwardBadgeRequest",
    "BadgeCreate",
    "BadgeRead",
    "BadgeUpdate",
    "UserBadgeRead",
    "BadgeManager",
    "badge_manager",
    "badges_router",
]
