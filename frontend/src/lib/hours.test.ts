import { expect, test } from 'bun:test';
import {
	formatarDataHora,
	formatHours,
	intervaloDoPeriodo,
	parseActiveSession,
	parseBoardHours,
	parseHourTotals,
	parseHoursSummary,
	parsePeriodo,
	parseProjetos,
	parseSessionPage
} from './hours';

test('formata horas e minutos', () => {
	expect(formatHours(0)).toBe('0min');
	expect(formatHours(90)).toBe('1min');
	expect(formatHours(3600)).toBe('1h 00min');
	expect(formatHours(5400)).toBe('1h 30min');
	expect(formatHours(-10)).toBe('0min');
});

test('descarta totais inválidos e mantém os válidos', () => {
	const totals = parseHourTotals([
		{
			board_id: 'board-1',
			board_title: 'Projeto',
			total_duration_seconds: 3600,
			sessions_count: 2,
			last_session_at: '2026-01-01T12:00:00Z'
		},
		{ board_id: 'board-2', board_title: 'Inválido', total_duration_seconds: 'x' },
		null
	]);

	expect(totals).toHaveLength(1);
	expect(totals[0]).toMatchObject({ board_id: 'board-1', sessions_count: 2 });
});

test('lê a visão do projeto e monta os membros', () => {
	const board = parseBoardHours({
		board_id: 'board-1',
		board_title: 'Projeto',
		total_duration_seconds: 5400,
		members: [
			{
				user: { id: 'u1', email: 'ana@example.com', nome: 'Ana' },
				total_duration_seconds: 3600,
				sessions_count: 2
			},
			{ user: { id: 'u2', email: 'sem-nome@example.com', nome: null }, total_duration_seconds: 1800, sessions_count: 1 }
		]
	});

	expect(board?.members).toHaveLength(2);
	expect(board?.members[0].user.nome).toBe('Ana');
	expect(board?.total_duration_seconds).toBe(5400);
	expect(parseBoardHours({ board_id: 'x' })).toBeNull();
});

test('lê o resumo de horas com total, sessões e projetos', () => {
	const resumo = parseHoursSummary({
		total_duration_seconds: 7200,
		sessions_count: 3,
		projects: [
			{
				board_id: 'board-1',
				board_title: 'Projeto',
				total_duration_seconds: 7200,
				sessions_count: 3,
				last_session_at: '2026-01-01T12:00:00Z'
			}
		]
	});

	expect(resumo).toMatchObject({ total_duration_seconds: 7200, sessions_count: 3 });
	expect(resumo?.projects).toHaveLength(1);
	expect(parseHoursSummary(null)).toBeNull();
	expect(parseHoursSummary({ total_duration_seconds: 'x' })).toBeNull();
});

test('deriva o total do resumo quando os campos agregados faltam', () => {
	const resumo = parseHoursSummary({
		projects: [
			{
				board_id: 'board-1',
				board_title: 'Projeto',
				total_duration_seconds: 3600,
				sessions_count: 2,
				last_session_at: null
			}
		]
	});

	expect(resumo).toEqual({
		total_duration_seconds: 3600,
		sessions_count: 2,
		projects: [
			{
				board_id: 'board-1',
				board_title: 'Projeto',
				total_duration_seconds: 3600,
				sessions_count: 2,
				last_session_at: null
			}
		]
	});
});

test('lê a página do histórico e descarta sessões inválidas', () => {
	const page = parseSessionPage({
		items: [
			{
				id: 's1',
				task_id: 't1',
				task_title: 'Tarefa',
				board_id: 'b1',
				board_title: 'Projeto',
				started_at: '2026-01-01T10:00:00Z',
				ended_at: '2026-01-01T11:00:00Z',
				duration_seconds: 3600
			},
			{
				id: 's2',
				board_id: 'b1',
				board_title: 'Projeto',
				started_at: 'data inválida',
				ended_at: '2026-01-01T11:00:00Z',
				duration_seconds: 3600
			},
			{ id: 's3', duration_seconds: 'muito' },
			null
		],
		next_cursor: 'cursor',
		has_more: true
	});

	expect(page?.items).toHaveLength(1);
	expect(page?.items[0]).toMatchObject({ id: 's1', task_title: 'Tarefa' });
	expect(page?.next_cursor).toBe('cursor');
	expect(page?.has_more).toBe(true);
	expect(parseSessionPage({ items: 'nada' })).toBeNull();
	expect(parseSessionPage(null)).toBeNull();
});

test('lê a sessão ativa e ignora payload nulo ou inválido', () => {
	expect(
		parseActiveSession({
			id: 's1',
			task_title: 'Tarefa',
			board_title: 'Projeto',
			started_at: '2026-01-01T10:00:00Z',
			status: 'active'
		})
	).toEqual({
		id: 's1',
		task_title: 'Tarefa',
		board_title: 'Projeto',
		started_at: '2026-01-01T10:00:00Z'
	});
	expect(parseActiveSession(null)).toBeNull();
	expect(parseActiveSession({ id: 's1', started_at: 'não é data' })).toBeNull();
});

test('lista os projetos acessíveis e descarta itens sem identificador', () => {
	expect(
		parseProjetos([
			{ id: 'b1', title: 'Projeto A', role: 'member', in_progress_task_count: 1 },
			{ id: 'b2' },
			null
		])
	).toEqual([{ id: 'b1', title: 'Projeto A' }]);
	expect(parseProjetos({})).toEqual([]);
});

test('monta os intervalos de período no fuso de São Paulo', () => {
	expect(parsePeriodo('mes')).toBe('mes');
	expect(parsePeriodo('30d')).toBe('30d');
	expect(parsePeriodo('desconhecido')).toBe('tudo');
	expect(parsePeriodo(null)).toBe('tudo');

	expect(intervaloDoPeriodo('tudo')).toBeNull();
	expect(intervaloDoPeriodo('mes', new Date('2026-12-12T12:00:00Z'))).toEqual({
		inicio: '2026-12-01T00:00:00',
		fim: '2027-01-01T00:00:00'
	});
	expect(intervaloDoPeriodo('30d', new Date('2026-12-12T12:00:00Z'))).toEqual({
		inicio: '2026-11-13T00:00:00',
		fim: '2026-12-13T00:00:00'
	});
	expect(intervaloDoPeriodo('30d', new Date('2026-12-12T02:00:00Z'))).toEqual({
		inicio: '2026-11-12T00:00:00',
		fim: '2026-12-12T00:00:00'
	});
});

test('formata datas no fuso de São Paulo', () => {
	expect(formatarDataHora('2026-12-12T12:00:00Z')).toBe('12/12/2026 09:00');
	expect(formatarDataHora('2026-01-01T02:30:00Z')).toBe('31/12/2025 23:30');
	expect(formatarDataHora('não é data')).toBe('');
});
