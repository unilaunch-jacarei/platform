import { expect, test } from 'bun:test';
import {
	activityTargetHref,
	burstSummaryVerb,
	filterAtividadeByTab,
	formatDuration,
	formatRelativeTime,
	groupAtividadeBursts,
	parseActivityFeed,
	parseActivityTab
} from './atividade';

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

test('interpreta papel_conta e gera deep-link com ?tarefa={id}', () => {
	const feed = parseActivityFeed({
		items: [
			{
				id: 'projeto:10',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 'task 1/2',
				task_title: 'Ajustar feed',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T12:00:00Z'
			},
			{
				id: 'companion:10',
				source: 'companion',
				action: 'session',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't-comp',
				task_title: 'Revisar API',
				actor: { id: 'u2', nome: 'Beto', email: 'beto@example.com', papel_conta: 'invalido' },
				duration_seconds: 1200,
				created_at: '2026-12-21T11:50:00Z'
			},
			{
				id: 'ponto:10',
				source: 'ponto',
				action: 'entry',
				board_id: 'b1',
				board_title: 'Plataforma',
				actor: { id: 'u3', nome: 'Caio', email: 'caio@example.com' },
				duration_seconds: 3600,
				created_at: '2026-12-21T11:40:00Z'
			}
		]
	})!;

	expect(feed[0].actorId).toBe('u1');
	expect(feed[0].actorRole).toBe('gerente');
	expect(feed[0].taskId).toBe('task 1/2');
	expect(feed[0].targetHref).toBe('/projetos/b1/quadro?tarefa=task%201%2F2');

	expect(feed[1].actorRole).toBeNull();
	expect(feed[1].targetHref).toBe('/projetos/b1/quadro?tarefa=t-comp');

	expect(feed[2].actorRole).toBeNull();
	expect(feed[2].targetHref).toBe('/projetos/b1');
	expect(activityTargetHref({ source: 'projeto', boardId: 'b1', taskId: null })).toBe(
		'/projetos/b1/quadro'
	);
	expect(activityTargetHref({ source: 'projeto', boardId: null, taskId: 't1' })).toBeNull();
});

test('filtra abas tudo, seguindo e entregas', () => {
	const items = parseActivityFeed({
		items: [
			{
				id: 'p1',
				source: 'projeto',
				action: 'updated',
				board_id: 'b1',
				board_title: 'Alfa',
				task_id: 't1',
				task_title: 'Entrega 1',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'desenvolvedor' },
				detail: 'Movida para Concluído',
				created_at: '2026-12-21T12:00:00Z'
			},
			{
				id: 'p2',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Alfa',
				task_id: 't2',
				task_title: 'Nova tarefa',
				actor: { id: 'u2', nome: 'Beto', email: 'beto@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T11:55:00Z'
			},
			{
				id: 'p3',
				source: 'ponto',
				action: 'entry',
				board_id: 'b1',
				board_title: 'Alfa',
				actor: { id: 'me', nome: 'Eu', email: 'eu@example.com' },
				created_at: '2026-12-21T11:50:00Z'
			}
		]
	})!;

	expect(parseActivityTab(null)).toBe('tudo');
	expect(parseActivityTab('invalida')).toBe('tudo');
	expect(parseActivityTab('seguindo')).toBe('seguindo');
	expect(parseActivityTab('entregas')).toBe('entregas');
	expect(parseActivityTab('publicacoes')).toBe('publicacoes');
	expect(parseActivityTab('salvos')).toBe('salvos');

	expect(filterAtividadeByTab(items, 'tudo', ['u2'], 'me').map((i) => i.id)).toEqual([
		'p1',
		'p2',
		'p3'
	]);
	expect(filterAtividadeByTab(items, 'seguindo', ['u2', 'me'], 'me').map((i) => i.id)).toEqual([
		'p2'
	]);
	expect(filterAtividadeByTab(items, 'seguindo', [], 'me')).toEqual([]);
	expect(filterAtividadeByTab(items, 'entregas', ['u2'], 'me').map((i) => i.id)).toEqual(['p1']);
	// As abas sociais (Publicações/Salvos) não exibem sinais automáticos.
	expect(filterAtividadeByTab(items, 'publicacoes', ['u2'], 'me')).toEqual([]);
	expect(filterAtividadeByTab(items, 'salvos', ['u2'], 'me')).toEqual([]);
});

test('agrupa ações repetidas em rajada do mesmo autor no mesmo Projeto', () => {
	const items = parseActivityFeed({
		items: [
			{
				id: 'c1',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't1',
				task_title: 'Tarefa 1',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T12:20:00Z'
			},
			{
				id: 'c2',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't2',
				task_title: 'Tarefa 2',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T12:10:00Z'
			},
			{
				id: 'c3',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't3',
				task_title: 'Tarefa 3',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T12:00:00Z'
			},
			// Outro autor no mesmo projeto: não agrupa com Ana
			{
				id: 'o1',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't4',
				task_title: 'Tarefa 4',
				actor: { id: 'u2', nome: 'Beto', email: 'beto@example.com' },
				created_at: '2026-12-21T11:55:00Z'
			},
			// Mesmo autor e ação, porém fora da janela de 30min
			{
				id: 'c4',
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Plataforma',
				task_id: 't5',
				task_title: 'Tarefa antiga',
				actor: { id: 'u1', nome: 'Ana', email: 'ana@example.com', papel_conta: 'gerente' },
				created_at: '2026-12-21T10:00:00Z'
			}
		]
	})!;

	const grouped = groupAtividadeBursts(items, 30);
	expect(grouped).toHaveLength(3);

	const burst = grouped[0];
	expect(burst.kind).toBe('burst');
	if (burst.kind === 'burst') {
		expect(burst.count).toBe(3);
		expect(burst.actorId).toBe('u1');
		expect(burst.actorRole).toBe('gerente');
		expect(burst.boardTitle).toBe('Plataforma');
		expect(burst.items.map((i) => i.id)).toEqual(['c1', 'c2', 'c3']);
		expect(burstSummaryVerb(burst)).toBe('criou 3 Tarefas');
	}

	expect(grouped[1].kind).toBe('single');
	expect(grouped[2].kind).toBe('single');
});
