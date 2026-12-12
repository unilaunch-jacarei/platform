import type { BadgeTier } from './badges.ts';

export type DashboardSummary = {
	hours_total_seconds: number;
	hours_week_seconds: number;
	active_projects: number;
	completed_projects: number;
	completed_tasks: number;
	completed_tasks_week: number;
	badges_earned: number;
	badges_month: number;
	average_progress_percent: number;
};

export type WeeklyActivityPoint = {
	date: string;
	duration_seconds: number;
};

export type RecentActivityKind = 'task' | 'badge' | 'publication';

export type RecentActivityItem = {
	kind: RecentActivityKind;
	description: string;
	occurred_at: string;
	board_id: string | null;
	board_title: string | null;
};

export type RecentBadge = {
	badge_id: string;
	name: string;
	icon: string | null;
	image_url: string | null;
	tier: BadgeTier;
	board_id: string | null;
	awarded_at: string;
};

export type Dashboard = {
	summary: DashboardSummary;
	weekly_activity: WeeklyActivityPoint[];
	recent_activity: RecentActivityItem[];
	recent_badges: RecentBadge[];
};

const ACTIVITY_KINDS: readonly RecentActivityKind[] = ['task', 'badge', 'publication'];
const BADGE_TIERS: readonly BadgeTier[] = ['common', 'rare', 'legendary'];

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' && !Array.isArray(value)
		? (value as BackendRecord)
		: null;
}

function asCount(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}

function asText(value: unknown): string | null {
	return typeof value === 'string' && value.trim() !== '' ? value : null;
}

function asDate(value: unknown): string | null {
	if (typeof value !== 'string') return null;
	return Number.isNaN(new Date(value).getTime()) ? null : value;
}

function asIsoDay(value: unknown): string | null {
	if (typeof value !== 'string') return null;
	const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
	if (!match) return null;
	const date = new Date(`${value}T12:00:00Z`);
	return Number.isNaN(date.getTime()) ? null : value;
}

function parseSummary(value: unknown): DashboardSummary {
	const summary = asRecord(value) ?? {};
	return {
		hours_total_seconds: asCount(summary.hours_total_seconds),
		hours_week_seconds: asCount(summary.hours_week_seconds),
		active_projects: asCount(summary.active_projects),
		completed_projects: asCount(summary.completed_projects),
		completed_tasks: asCount(summary.completed_tasks),
		completed_tasks_week: asCount(summary.completed_tasks_week),
		badges_earned: asCount(summary.badges_earned),
		badges_month: asCount(summary.badges_month),
		average_progress_percent: Math.min(100, asCount(summary.average_progress_percent))
	};
}

function parseWeeklyActivity(value: unknown): WeeklyActivityPoint[] {
	if (!Array.isArray(value)) return [];
	return value.flatMap((item) => {
		const point = asRecord(item);
		const date = asIsoDay(point?.date);
		const duration = point?.duration_seconds;
		if (!point || !date || typeof duration !== 'number' || !Number.isFinite(duration) || duration < 0) {
			return [];
		}
		return [{ date, duration_seconds: Math.floor(duration) }];
	});
}

function parseRecentActivity(value: unknown): RecentActivityItem[] {
	if (!Array.isArray(value)) return [];
	return value.flatMap((item) => {
		const activity = asRecord(item);
		const kind = activity?.kind;
		const description = asText(activity?.description);
		const occurredAt = asDate(activity?.occurred_at);
		if (
			!activity ||
			!description ||
			!occurredAt ||
			!ACTIVITY_KINDS.includes(kind as RecentActivityKind)
		) {
			return [];
		}
		return [
			{
				kind: kind as RecentActivityKind,
				description,
				occurred_at: occurredAt,
				board_id: asText(activity.board_id),
				board_title: asText(activity.board_title)
			}
		];
	});
}

function parseRecentBadges(value: unknown): RecentBadge[] {
	if (!Array.isArray(value)) return [];
	return value.flatMap((item) => {
		const badge = asRecord(item);
		const badgeId = asText(badge?.badge_id);
		const name = asText(badge?.name);
		const awardedAt = asDate(badge?.awarded_at);
		if (!badge || !badgeId || !name || !awardedAt) return [];
		return [
			{
				badge_id: badgeId,
				name,
				icon: asText(badge.icon),
				image_url: asText(badge.image_url),
				tier: BADGE_TIERS.includes(badge.tier as BadgeTier)
					? (badge.tier as BadgeTier)
					: 'common',
				board_id: asText(badge.board_id),
				awarded_at: awardedAt
			}
		];
	});
}

export function isNewUserDashboard(dashboard: Dashboard): boolean {
	const { summary } = dashboard;
	const indicators = [
		summary.hours_total_seconds,
		summary.hours_week_seconds,
		summary.active_projects,
		summary.completed_projects,
		summary.completed_tasks,
		summary.completed_tasks_week,
		summary.badges_earned,
		summary.badges_month,
		summary.average_progress_percent
	];
	return (
		indicators.every((value) => value === 0) &&
		dashboard.recent_activity.length === 0 &&
		dashboard.recent_badges.length === 0 &&
		dashboard.weekly_activity.every((point) => point.duration_seconds === 0)
	);
}

export function formatChartHours(totalSeconds: number): string {
	const safe = Math.max(0, Math.floor(totalSeconds));
	const hours = Math.floor(safe / 3600);
	const minutes = Math.floor((safe % 3600) / 60);
	if (hours === 0) return `${minutes}min`;
	return minutes === 0 ? `${hours}h` : `${hours}h${String(minutes).padStart(2, '0')}`;
}

const ACTIVITY_DATE_FORMAT = new Intl.DateTimeFormat('pt-BR', {
	timeZone: 'America/Sao_Paulo',
	day: '2-digit',
	month: '2-digit',
	year: 'numeric',
	hour: '2-digit',
	minute: '2-digit',
	hourCycle: 'h23'
});

export function formatActivityDate(value: string): string {
	const date = new Date(value);
	if (Number.isNaN(date.getTime())) return '';
	return ACTIVITY_DATE_FORMAT.format(date).replace(', ', ' às ');
}

function weekday(value: string, style: 'short' | 'long'): string {
	const date = new Date(`${value}T12:00:00`);
	if (Number.isNaN(date.getTime())) return '';
	return date.toLocaleDateString('pt-BR', { weekday: style }).replace('.', '');
}

export function formatWeekdayShort(value: string): string {
	return weekday(value, 'short');
}

export function formatWeekdayLong(value: string): string {
	return weekday(value, 'long');
}

export function parseDashboard(payload: unknown): Dashboard | null {
	const envelope = asRecord(payload);
	if (!envelope) return null;
	return {
		summary: parseSummary(envelope.summary),
		weekly_activity: parseWeeklyActivity(envelope.weekly_activity),
		recent_activity: parseRecentActivity(envelope.recent_activity),
		recent_badges: parseRecentBadges(envelope.recent_badges)
	};
}
