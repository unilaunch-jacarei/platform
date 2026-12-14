import { expect, test } from 'bun:test';
import {
	formatActivityDate,
	formatChartHours,
	formatWeekdayLong,
	formatWeekdayShort,
	isNewUserDashboard,
	parseDashboard
} from './dashboard';

const envelope = {
	summary: {
		hours_total_seconds: 36000,
		hours_week_seconds: 5400,
		active_projects: 3,
		completed_projects: 1,
		completed_tasks: 12,
		completed_tasks_week: 4,
		badges_earned: 5,
		badges_month: 2,
		average_progress_percent: 64
	},
	weekly_activity: [
		{ date: '2026-12-07', duration_seconds: 3600 },
		{ date: '2026-12-08', duration_seconds: 0 },
		{ date: '2026-12-09', duration_seconds: 1800 }
	],
	recent_activity: [
		{
			kind: 'task',
			description: 'Concluiu a tarefa “Montar apresentação”.',
			occurred_at: '2026-12-09T15:00:00Z',
			board_id: 'board-1',
			board_title: 'Projeto A'
		},
		{
			kind: 'publication',
			description: 'Primeira entrega da semana.',
			occurred_at: '2026-12-08T12:00:00+00:00',
			board_id: null,
			board_title: null
		}
	],
	recent_badges: [
		{
			badge_id: 'badge-1',
			name: 'Maratonista',
			icon: '★',
			image_url: null,
			tier: 'rare',
			board_id: 'board-1',
			awarded_at: '2026-12-09T15:00:00Z'
		}
	]
};

test('lê o envelope completo do Dashboard', () => {
	const dashboard = parseDashboard(envelope);

	expect(dashboard?.summary.hours_week_seconds).toBe(5400);
	expect(dashboard?.summary.average_progress_percent).toBe(64);
	expect(dashboard?.weekly_activity).toHaveLength(3);
	expect(dashboard?.recent_activity[0]).toMatchObject({
		kind: 'task',
		board_title: 'Projeto A'
	});
	expect(dashboard?.recent_badges[0]).toMatchObject({ name: 'Maratonista', tier: 'rare' });
});

test('não derruba a página quando o envelope não é um objeto', () => {
	expect(parseDashboard(null)).toBeNull();
	expect(parseDashboard('texto')).toBeNull();
	expect(parseDashboard([1, 2, 3])).toBeNull();
});

test('zera indicadores ausentes ou malformados e aceita listas vazias', () => {
	const dashboard = parseDashboard({
		summary: { hours_week_seconds: 'x', active_projects: -2, completed_tasks: 3.7 },
		weekly_activity: [],
		recent_activity: [],
		recent_badges: []
	});

	expect(dashboard?.summary).toEqual({
		hours_total_seconds: 0,
		hours_week_seconds: 0,
		active_projects: 0,
		completed_projects: 0,
		completed_tasks: 3,
		completed_tasks_week: 0,
		badges_earned: 0,
		badges_month: 0,
		average_progress_percent: 0
	});
	expect(dashboard?.weekly_activity).toEqual([]);
	expect(dashboard?.recent_activity).toEqual([]);
	expect(dashboard?.recent_badges).toEqual([]);
	expect(parseDashboard({})?.summary.hours_total_seconds).toBe(0);
});

test('descarta itens inválidos e preserva os válidos', () => {
	const dashboard = parseDashboard({
		weekly_activity: [
			{ date: '2026-12-07', duration_seconds: 0 },
			{ date: 'ontem', duration_seconds: 120 },
			{ date: '2026-12-09', duration_seconds: 'x' },
			null
		],
		recent_activity: [
			{ kind: 'task', description: 'Válida', occurred_at: '2026-12-09T15:00:00Z' },
			{ kind: 'inventado', description: 'Tipo desconhecido', occurred_at: '2026-12-09T15:00:00Z' },
			{ kind: 'badge', description: null, occurred_at: '2026-12-09T15:00:00Z' },
			{ kind: 'badge', description: 'Data ruim', occurred_at: 'sem-data' }
		],
		recent_badges: [
			{
				badge_id: 'badge-1',
				name: 'Válida',
				tier: 'inventado',
				awarded_at: '2026-12-09T15:00:00Z'
			},
			{ badge_id: null, name: 'Sem id', awarded_at: '2026-12-09T15:00:00Z' },
			{ badge_id: 'badge-2', name: 'Sem data', awarded_at: 'sem-data' }
		]
	});

	expect(dashboard?.weekly_activity).toEqual([{ date: '2026-12-07', duration_seconds: 0 }]);
	expect(dashboard?.recent_activity).toHaveLength(1);
	expect(dashboard?.recent_activity[0]).toMatchObject({
		kind: 'task',
		board_id: null,
		board_title: null
	});
	expect(dashboard?.recent_badges).toHaveLength(1);
	expect(dashboard?.recent_badges[0]).toMatchObject({
		name: 'Válida',
		tier: 'common',
		icon: null,
		image_url: null
	});
});

test('mantém o dia zerado no gráfico', () => {
	const dashboard = parseDashboard({
		weekly_activity: [
			{ date: '2026-12-07', duration_seconds: 0 },
			{ date: '2026-12-08', duration_seconds: 3600 }
		]
	});

	expect(dashboard?.weekly_activity.map((point) => point.duration_seconds)).toEqual([0, 3600]);
});

test('identifica o usuário novo quando não há nenhum dado', () => {
	const vazio = parseDashboard({
		summary: {},
		weekly_activity: [
			{ date: '2026-12-07', duration_seconds: 0 },
			{ date: '2026-12-08', duration_seconds: 0 }
		]
	});

	if (!vazio) throw new Error('envelope vazio deveria ser lido');
	expect(isNewUserDashboard(vazio)).toBe(true);
	expect(isNewUserDashboard({ ...vazio, recent_badges: envelope.recent_badges as never })).toBe(false);
	expect(isNewUserDashboard({ ...vazio, summary: { ...vazio.summary, active_projects: 1 } })).toBe(false);
});

test('formata segundos do gráfico de forma compacta', () => {
	expect(formatChartHours(0)).toBe('0min');
	expect(formatChartHours(1800)).toBe('30min');
	expect(formatChartHours(3600)).toBe('1h');
	expect(formatChartHours(5400)).toBe('1h30');
	expect(formatChartHours(-60)).toBe('0min');
});

test('formata a data da atividade no fuso de São Paulo', () => {
	expect(formatActivityDate('2026-12-09T15:00:00Z')).toBe('09/12/2026 às 12:00');
	expect(formatActivityDate('sem-data')).toBe('');
});

test('formata o dia da semana a partir da data do gráfico', () => {
	expect(formatWeekdayShort('2026-12-07')).toBe('seg');
	expect(formatWeekdayLong('2026-12-07')).toBe('segunda-feira');
	expect(formatWeekdayShort('2026-12-13')).toBe('dom');
});
