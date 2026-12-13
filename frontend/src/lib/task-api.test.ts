import { afterEach, describe, expect, test } from 'bun:test';
import { fetchTaskDetail } from './task-api';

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

const payload = {
	id: 'task-1',
	column_id: 'column-1',
	title: 'Entregar o detalhe',
	description: null,
	assignee_id: null,
	priority: 'medium',
	due_date: null,
	position: 0,
	completed_at: null,
	created_at: '2026-12-01T09:00:00',
	updated_at: '2026-12-01T09:00:00',
	column: { id: 'column-1', name: 'A Fazer', status: 'backlog' },
	assignee: null
};

function header(init: RequestInit, name: string): string | null {
	return new Headers(init.headers).get(name);
}

describe('fetchTaskDetail', () => {
	test('busca o detalhe na rota de tarefas do BFF', async () => {
		const calls = mockFetch(() => Response.json(payload));

		const detail = await fetchTaskDetail('task-1');

		expect(calls).toHaveLength(1);
		expect(calls[0].url).toBe('/api/boards/tasks/task-1');
		expect(header(calls[0].init, 'accept')).toBe('application/json');
		expect(detail?.title).toBe('Entregar o detalhe');
		expect(detail?.column.name).toBe('A Fazer');
	});

	test('devolve null quando o backend responde erro', async () => {
		mockFetch(() => Response.json({ detail: 'Tarefa não encontrada' }, { status: 404 }));

		expect(await fetchTaskDetail('task-1')).toBeNull();
	});

	test('devolve null quando a resposta não é o detalhe esperado', async () => {
		mockFetch(() => Response.json({ id: 'task-1' }));

		expect(await fetchTaskDetail('task-1')).toBeNull();
	});

	test('devolve null quando a conexão falha', async () => {
		globalThis.fetch = (async () => {
			throw new TypeError('network');
		}) as unknown as typeof globalThis.fetch;

		expect(await fetchTaskDetail('task-1')).toBeNull();
	});
});
