import { describe, expect, test } from 'bun:test';
import { badgeProgress, formatBadgeDate, parseBadgeOverview, type BadgeAchievement } from './badges';

const achievement = {
	award_id: null,
	awarded_at: null,
	completed_seconds: 18_000,
	target_seconds: 36_000
} as BadgeAchievement;

describe('badges', () => {
	test('calcula e limita o progresso', () => {
		expect(badgeProgress(achievement)).toBe(50);
		expect(badgeProgress({ ...achievement, completed_seconds: 54_000 })).toBe(100);
		expect(badgeProgress({ ...achievement, award_id: 'award' })).toBe(100);
	});

	test('não inventa progresso para conquistas por mérito', () => {
		expect(badgeProgress({ ...achievement, completed_seconds: null, target_seconds: null })).toBeNull();
	});

	test('valida o envelope da API', () => {
		expect(parseBadgeOverview({ achievements: [], projects: [], can_create_global: false })).not.toBeNull();
		expect(parseBadgeOverview({ achievements: null, projects: [] })).toBeNull();
	});

	test('descarta conquistas e projetos malformados', () => {
		const overview = parseBadgeOverview({
			achievements: [
				{
					badge: { id: 'b1', name: 'Primeira', description: null, tier: 'common', relief_svg: null },
					board_title: null,
					award_id: null,
					awarded_at: null,
					completed_seconds: 3600,
					target_seconds: 7200
				},
				{ badge: null, award_id: 'a1' },
				{ award_id: 'a2' }
			],
			projects: [
				{ id: 'p1', title: 'Projeto', can_create: true },
				{ id: 'p2' }
			],
			can_create_global: false
		});

		expect(overview?.achievements).toHaveLength(1);
		expect(overview?.achievements[0].badge.name).toBe('Primeira');
		expect(overview?.projects).toHaveLength(1);
	});

	test('formata e rejeita datas inválidas', () => {
		expect(formatBadgeDate('2026-12-04T12:00:00Z')).toContain('2026');
		expect(formatBadgeDate('não é data')).toBe('');
	});
});
