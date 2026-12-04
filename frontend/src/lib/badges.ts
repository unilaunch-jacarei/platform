export type BadgeTier = 'common' | 'rare' | 'legendary';

export type Badge = {
	id: string;
	board_id: string | null;
	name: string;
	description: string | null;
	tier: BadgeTier;
	relief_svg: string | null;
	grant_type: 'automatic' | 'merit';
	criteria_type: 'hours_worked' | null;
	criteria_value: number | null;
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

export function parseBadgeOverview(value: unknown): BadgeOverview | null {
	if (!value || typeof value !== 'object') return null;
	const data = value as Record<string, unknown>;
	if (!Array.isArray(data.achievements) || !Array.isArray(data.projects)) return null;
	return data as unknown as BadgeOverview;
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
