import { afterEach, describe, expect, test } from 'bun:test';
import { fetchTaskActivity } from './task-activity-api.ts';

type Call = { url: string; init: RequestInit };

const originalFetch = globalThis.fetch;

afterEach(() => {
	globalThis.fetch = originalFetch;
});

function mockFetch(factory: (call: Call) => Response): Call[] {
	const calls: Call[] = [];
	globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
		const call = { url: String(input), init: init ?? {} };
		calls.push(call);
		return factory(call);
	}) as unknown as typeof globalThis.fetch;
	return calls;
}

const page = {
	items: [
		{
			id: 'audit-1',
			kind: 'change',
			action: 'CREATED',
			description: 'Tarefa criada na coluna A Fazer',
			actor: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
			created_at: '2026-12-13T10:00:00'
		}
	],
	next_cursor: 'cursor-1',
	has_more: true
};

describe('fetchTaskActivity', () => {
	test('lê a primeira página na rota do BFF', async () => {
		const calls = mockFetch(() => Response.json(page));

		const result = await fetchTaskActivity('task-1');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/activity');
		expect(result.ok).toBe(true);
		if (!result.ok) return;
		expect(result.page.items[0].description).toBe('Tarefa criada na coluna A Fazer');
		expect(result.page.next_cursor).toBe('cursor-1');
	});

	test('pede a página seguinte pelo cursor', async () => {
		const calls = mockFetch(() => Response.json({ items: [], has_more: false }));

		await fetchTaskActivity('task-1', 'cursor-2');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/activity?cursor=cursor-2');
	});

	test('avisa quando o acesso à tarefa não existe mais', async () => {
		mockFetch(() => Response.json({ detail: 'Board não encontrado' }, { status: 403 }));

		const result = await fetchTaskActivity('task-1');

		expect(result).toEqual({
			ok: false,
			error: 'Você não tem mais acesso a esta tarefa.'
		});
	});

	test('avisa quando a conexão falha', async () => {
		globalThis.fetch = (async () => {
			throw new TypeError('network');
		}) as unknown as typeof globalThis.fetch;

		const result = await fetchTaskActivity('task-1');

		expect(result.ok).toBe(false);
		if (result.ok) return;
		expect(result.error).toBe(
			'Não foi possível conectar ao serviço de tarefas. Tente novamente.'
		);
	});
});
