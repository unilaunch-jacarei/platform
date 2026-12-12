export type BadgeTier = 'common' | 'rare' | 'legendary';

export type Badge = {
	id: string;
	name: string;
	description: string | null;
	tier: BadgeTier;
	relief_svg: string | null;
};

export type BadgeAchievement = {
	badge: Badge;
	board_title: string | null;
	award_id: string | null;
	awarded_at: string | null;
	completed_seconds: number | null;
	target_seconds: number | null;
};

export type BadgeOverview = {
	achievements: BadgeAchievement[];
	projects: { id: string; title: string; can_create: boolean }[];
	can_create_global: boolean;
};

type BackendRecord = Record<string, unknown>;

const TIERS: readonly BadgeTier[] = ['common', 'rare', 'legendary'];

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function asSeconds(value: unknown): number | null {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : null;
}

function parseAchievement(value: unknown): BadgeAchievement | null {
	const achievement = asRecord(value);
	const badge = asRecord(achievement?.badge);
	if (
		!achievement ||
		!badge ||
		typeof badge.id !== 'string' ||
		typeof badge.name !== 'string'
	) {
		return null;
	}

	return {
		badge: {
			id: badge.id,
			name: badge.name,
			description: typeof badge.description === 'string' ? badge.description : null,
			tier: TIERS.includes(badge.tier as BadgeTier) ? (badge.tier as BadgeTier) : 'common',
			relief_svg: typeof badge.relief_svg === 'string' ? badge.relief_svg : null
		},
		board_title: typeof achievement.board_title === 'string' ? achievement.board_title : null,
		award_id: typeof achievement.award_id === 'string' ? achievement.award_id : null,
		awarded_at: typeof achievement.awarded_at === 'string' ? achievement.awarded_at : null,
		completed_seconds: asSeconds(achievement.completed_seconds),
		target_seconds: asSeconds(achievement.target_seconds)
	};
}

function parseProject(value: unknown): BadgeOverview['projects'][number] | null {
	const project = asRecord(value);
	if (!project || typeof project.id !== 'string' || typeof project.title !== 'string') {
		return null;
	}
	return { id: project.id, title: project.title, can_create: project.can_create === true };
}

export function parseBadgeOverview(value: unknown): BadgeOverview | null {
	const data = asRecord(value);
	if (!data || !Array.isArray(data.achievements) || !Array.isArray(data.projects)) return null;

	return {
		achievements: data.achievements.flatMap((item) => {
			const achievement = parseAchievement(item);
			return achievement ? [achievement] : [];
		}),
		projects: data.projects.flatMap((item) => {
			const project = parseProject(item);
			return project ? [project] : [];
		}),
		can_create_global: data.can_create_global === true
	};
}

export function badgeProgress(achievement: BadgeAchievement): number | null {
	if (achievement.award_id) return 100;
	if (achievement.completed_seconds == null || achievement.target_seconds == null) return null;
	if (achievement.target_seconds <= 0) return 0;
	return Math.min(100, Math.round((achievement.completed_seconds / achievement.target_seconds) * 100));
}

export function formatBadgeDate(value: string | null): string {
	if (!value) return '';
	const date = new Date(value);
	return Number.isNaN(date.getTime())
		? ''
		: date.toLocaleDateString('pt-BR', { day: '2-digit', month: 'long', year: 'numeric' });
}
