from backend.domains.badges.manager import BadgeManager, badge_manager
from backend.domains.badges.models import (
    Badge,
    BadgeCriteriaType,
    BadgeGrantType,
    BadgeRaridade,
    UserBadge,
)
from backend.domains.badges.routes import badges_router
from backend.domains.badges.schemas import (
    MAX_PINNED_BADGES,
    AwardBadgeRequest,
    BadgeCreate,
    BadgeRead,
    BadgeUpdate,
    ComunidadeBadgeAwardRead,
    ComunidadeUserRead,
    PinBadgeRequest,
    UserBadgeRead,
)

__all__ = [
    "Badge",
    "BadgeCriteriaType",
    "BadgeGrantType",
    "BadgeRaridade",
    "UserBadge",
    "AwardBadgeRequest",
    "BadgeCreate",
    "BadgeRead",
    "BadgeUpdate",
    "ComunidadeBadgeAwardRead",
    "ComunidadeUserRead",
    "MAX_PINNED_BADGES",
    "PinBadgeRequest",
    "UserBadgeRead",
    "BadgeManager",
    "badge_manager",
    "badges_router",
]
