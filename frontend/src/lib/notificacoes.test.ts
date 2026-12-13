import { describe, expect, test } from 'bun:test';
import {
	markAllNotificationsRead,
	markNotificationRead,
	notificationBellLabel,
	notificationPathLabel,
	parseNotificacao,
	parseNotificacaoContagem,
	parseNotificacaoPage,
	type Notificacao
} from './notificacoes';

function notificacaoPayload(overrides: Record<string, unknown> = {}): Record<string, unknown> {
	return {
		id: 'notificacao-1',
		type: 'comment',
		description: 'Comentou na sua publicação.',
		actor: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
		count: 1,
		path: '/comunidade',
		is_read: false,
		created_at: '2026-12-06T11:00:00Z',
		read_at: null,
		...overrides
	};
}

describe('parseNotificacaoPage', () => {
	test('mapeia itens, cursor e flag de próxima página', () => {
		const page = parseNotificacaoPage({
			items: [notificacaoPayload()],
			next_cursor: 'cursor-abc',
			has_more: true
		});

		expect(page).not.toBeNull();
		expect(page?.next_cursor).toBe('cursor-abc');
		expect(page?.has_more).toBe(true);
		expect(page?.items).toHaveLength(1);
		expect(page?.items[0]).toMatchObject({
			id: 'notificacao-1',
			type: 'comment',
			description: 'Comentou na sua publicação.',
			count: 1,
			path: '/comunidade',
			is_read: false,
			read_at: null,
			actor: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' }
		});
	});

	test('descarta itens malformados sem derrubar a página', () => {
		const page = parseNotificacaoPage({
			items: [
				notificacaoPayload(),
				notificacaoPayload({ id: 42 }),
				notificacaoPayload({ type: 'mensagem' }),
				notificacaoPayload({ description: null }),
				notificacaoPayload({ created_at: 123 })
			]
		});

		expect(page?.items.map((item) => item.id)).toEqual(['notificacao-1']);
	});

	test('aceita lista vazia e cursor ausente', () => {
		const page = parseNotificacaoPage({ items: [] });

		expect(page).toEqual({ items: [], next_cursor: null, has_more: false });
	});

	test('normaliza cursor vazio e flag de próxima página inválida', () => {
		const page = parseNotificacaoPage({
			items: [],
			next_cursor: '   ',
			has_more: 'sim'
		});

		expect(page?.next_cursor).toBeNull();
		expect(page?.has_more).toBe(false);
	});

	test('rejeita payload inválido', () => {
		expect(parseNotificacaoPage(null)).toBeNull();
		expect(parseNotificacaoPage({})).toBeNull();
		expect(parseNotificacaoPage({ items: 'nada' })).toBeNull();
	});
});

describe('parseNotificacao', () => {
	test('normaliza campos ausentes e tipos errados', () => {
		const notificacao = parseNotificacao(
			notificacaoPayload({ count: null, is_read: 'sim', path: undefined, read_at: 10 })
		);

		expect(notificacao?.count).toBe(0);
		expect(notificacao?.is_read).toBe(false);
		expect(notificacao?.path).toBe('/comunidade');
		expect(notificacao?.read_at).toBeNull();
	});

	test('aceita autor nulo', () => {
		const notificacao = parseNotificacao(
			notificacaoPayload({ type: 'badge', actor: null, path: '/conquistas' })
		);

		expect(notificacao?.actor).toBeNull();
		expect(notificacao?.type).toBe('badge');
	});

	test('normaliza autor com tipos errados para nulo', () => {
		expect(parseNotificacao(notificacaoPayload({ actor: { id: 1 } }))?.actor).toBeNull();
		expect(parseNotificacao(notificacaoPayload({ actor: 'Ana' }))?.actor).toBeNull();
	});

	test('exige identificador, tipo, descrição e data válidos', () => {
		expect(parseNotificacao(notificacaoPayload())).not.toBeNull();
		expect(parseNotificacao(null)).toBeNull();
		expect(parseNotificacao({ ...notificacaoPayload(), id: undefined })).toBeNull();
		expect(parseNotificacao({ ...notificacaoPayload(), type: 'curtida' })).toBeNull();
		expect(parseNotificacao({ ...notificacaoPayload(), description: 10 })).toBeNull();
		expect(parseNotificacao({ ...notificacaoPayload(), created_at: null })).toBeNull();
	});

	test('normaliza contagem negativa e decimal para inteiro não negativo', () => {
		expect(parseNotificacao(notificacaoPayload({ count: -3 }))?.count).toBe(0);
		expect(parseNotificacao(notificacaoPayload({ count: 2.9 }))?.count).toBe(2);
	});

	test('aceita os tipos de conversa de tarefa com o caminho do deep link', () => {
		for (const tipo of ['task_comment', 'task_reply', 'task_mention'] as const) {
			const notificacao = parseNotificacao(
				notificacaoPayload({
					type: tipo,
					path: '/?board=board-1&task=task-1'
				})
			);
			expect(notificacao?.type).toBe(tipo);
			expect(notificacao?.path).toBe('/?board=board-1&task=task-1');
		}
	});

	test('mantém o item agrupado não lido e com a contagem recebida', () => {
		const notificacao = parseNotificacao(
			notificacaoPayload({ type: 'like', count: 4, description: '4 pessoas curtiram sua publicação.' })
		);

		expect(notificacao?.type).toBe('like');
		expect(notificacao?.count).toBe(4);
		expect(notificacao?.is_read).toBe(false);
	});

	test('lê a versão da imagem do autor, com presença, ausência e payload malformado', () => {
		const comImagem = parseNotificacao(
			notificacaoPayload({
				actor: {
					id: 'user-1',
					nome: 'Ana',
					email: 'ana@example.com',
					imagem: { versao: '6f2a8c1e-0000-4000-8000-000000000004' }
				}
			})
		);
		const semImagem = parseNotificacao(notificacaoPayload());
		const malformada = parseNotificacao(
			notificacaoPayload({
				actor: { id: 'user-1', nome: 'Ana', email: 'ana@example.com', imagem: ['x'] }
			})
		);

		expect(comImagem?.actor?.imagem).toEqual({
			versao: '6f2a8c1e-0000-4000-8000-000000000004'
		});
		expect(semImagem?.actor?.imagem).toBeNull();
		expect(malformada?.actor?.imagem).toBeNull();
	});
});

describe('parseNotificacaoContagem', () => {
	test('lê o total de não lidas', () => {
		expect(parseNotificacaoContagem({ unread: 7 })).toBe(7);
		expect(parseNotificacaoContagem({ unread: 0 })).toBe(0);
	});

	test('devolve nulo para contagem ausente ou inválida', () => {
		expect(parseNotificacaoContagem(null)).toBeNull();
		expect(parseNotificacaoContagem({})).toBeNull();
		expect(parseNotificacaoContagem({ unread: '7' })).toBeNull();
		expect(parseNotificacaoContagem({ unread: -1 })).toBeNull();
		expect(parseNotificacaoContagem({ unread: Number.NaN })).toBeNull();
	});
});

describe('notificationPathLabel', () => {
	test('descreve o módulo relacionado a partir do caminho', () => {
		expect(notificationPathLabel('/comunidade')).toBe('Abrir Comunidade');
		expect(notificationPathLabel('/conquistas')).toBe('Abrir Conquistas');
		expect(notificationPathLabel('/')).toBe('Abrir Kanban');
		expect(notificationPathLabel('/outro')).toBe('Abrir módulo relacionado');
	});

	test('reconhece o caminho do deep link da Tarefa', () => {
		expect(notificationPathLabel('/?board=board-1&task=task-1')).toBe(
			'Abrir tarefa no Kanban'
		);
		expect(notificationPathLabel('/?board=board-1')).toBe('Abrir Kanban');
	});
});

describe('notificationBellLabel', () => {
	test('descreve o contador para leitores de tela', () => {
		expect(notificationBellLabel(null)).toBe('Notificações');
		expect(notificationBellLabel(0)).toBe('Notificações, nenhuma não lida');
		expect(notificationBellLabel(1)).toBe('Notificações, 1 não lida');
		expect(notificationBellLabel(4)).toBe('Notificações, 4 não lidas');
	});
});

describe('marcação local', () => {
	const itens: Notificacao[] = [
		parseNotificacao(notificacaoPayload({ id: 'a' }))!,
		parseNotificacao(notificacaoPayload({ id: 'b', is_read: true }))!
	];

	test('marcar uma preserva a ordem e altera apenas o item alvo', () => {
		const atualizados = markNotificationRead(itens, 'a', '2026-12-06T12:00:00Z');

		expect(atualizados.map((item) => [item.id, item.is_read])).toEqual([
			['a', true],
			['b', true]
		]);
		expect(atualizados[0].read_at).toBe('2026-12-06T12:00:00Z');
	});

	test('marcar todas deixa o restante no mesmo estado', () => {
		const atualizados = markAllNotificationsRead(itens, '2026-12-06T12:00:00Z');

		expect(atualizados.every((item) => item.is_read)).toBe(true);
		expect(atualizados.map((item) => item.id)).toEqual(['a', 'b']);
	});
});
