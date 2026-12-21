import { expect, test } from 'bun:test';
import { formatDuration, formatRelativeTime, parseActivityFeed } from './atividade';

test('ordena sinais do mais recente para o mais antigo e rotula a fonte', () => {
	const feed = parseActivityFeed({
		items: [
			{
				id: 'projeto:1',
				source: 'projeto',
				action: 'created',
				board_id: 'p1',
				board_title: 'Projeto Alfa',
				task_id: 't1',
				task_title: 'Configurar deploy',
				actor: { id: 'u1', nome: 'Lia', email: 'lia@example.com' },
				detail: 'Tarefa criada na coluna A Fazer',
				created_at: '2026-12-21T10:00:00Z'
			},
			{
				id: 'projeto:2',
				source: 'projeto',
				action: 'updated',
				board_id: 'p1',
				board_title: 'Projeto Alfa',
				task_id: 't1',
				task_title: 'Configurar deploy',
				actor: { id: 'u1', nome: 'Lia', email: 'lia@example.com' },
				detail: 'Movida para coluna Concluído',
				created_at: '2026-12-21T12:00:00Z'
			},
			{
				id: 'ponto:1',
				source: 'ponto',
				action: 'entry',
				board_id: 'p1',
				board_title: 'Projeto Alfa',
				actor: { id: 'u2', nome: 'João', email: 'joao@example.com' },
				duration_seconds: 1800,
				created_at: '2026-12-21T11:00:00Z'
			},
			{
				id: 'companion:1',
				source: 'companion',
				action: 'session',
				board_id: 'p1',
				board_title: 'Projeto Alfa',
				task_id: 't1',
				task_title: 'Configurar deploy',
				actor: { id: 'u2', nome: 'João', email: 'joao@example.com' },
				duration_seconds: 3600,
				created_at: '2026-12-21T11:30:00Z'
			}
		]
	});

	expect(feed).not.toBeNull();
	expect(feed!.map((item) => item.id)).toEqual(['projeto:2', 'companion:1', 'ponto:1', 'projeto:1']);
	expect(feed![0].sourceLabel).toBe('Projeto');
	expect(feed![0].isDelivery).toBe(true);
	expect(feed![0].verb).toBe('concluiu a Tarefa');
	expect(feed![0].target).toBe('Configurar deploy');
	expect(feed![1].sourceLabel).toBe('Companion');
	expect(feed![1].sourceTone).toBe('brand');
	expect(feed![1].verb).toBe('trabalhou na Tarefa');
	expect(feed![2].sourceLabel).toBe('Ponto');
	expect(feed![2].sourceTone).toBe('info');
	expect(feed![2].verb).toBe('registrou Ponto no Projeto');
	expect(feed![3].verb).toBe('criou a Tarefa');
});

test('descarta itens inválidos e fontes desconhecidas', () => {
	const feed = parseActivityFeed({
		items: [
			null,
			{ id: 'x', source: 'desconhecida', action: 'created', created_at: '2026-12-21T10:00:00Z' },
			{ id: 'y', source: 'projeto', action: 'created', created_at: 'data-ruim' },
			{
				id: 'z',
				source: 'ponto',
				action: 'entry',
				created_at: '2026-12-21T10:00:00Z'
			}
		]
	});

	expect(feed).not.toBeNull();
	expect(feed!.map((item) => item.id)).toEqual(['z']);
	expect(parseActivityFeed(null)).toBeNull();
	expect(parseActivityFeed({ items: 'nada' })).toBeNull();
});

test('aceita feed vazio', () => {
	expect(parseActivityFeed({ items: [] })).toEqual([]);
});

test('formata duração e tempo relativo em PT-BR', () => {
	expect(formatDuration(0)).toBe('0min');
	expect(formatDuration(59 * 60)).toBe('59min');
	expect(formatDuration(3600)).toBe('1h');
	expect(formatDuration(5400)).toBe('1h 30min');

	const now = new Date('2026-12-21T12:00:00Z').getTime();
	expect(formatRelativeTime('2026-12-21T11:59:30Z', now)).toBe('agora mesmo');
	expect(formatRelativeTime('2026-12-21T11:50:00Z', now)).toBe('há 10min');
	expect(formatRelativeTime('2026-12-21T10:00:00Z', now)).toBe('há 2h');
	expect(formatRelativeTime('2026-12-19T12:00:00Z', now)).toBe('há 2d');
	expect(formatRelativeTime('data-ruim', now)).toBe('');
});
