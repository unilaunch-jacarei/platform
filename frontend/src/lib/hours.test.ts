import { expect, test } from 'bun:test';
import { formatHours, parseBoardHours, parseHourTotals } from './hours';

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
