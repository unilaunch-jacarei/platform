import { afterEach, describe, expect, test } from 'bun:test';
import { fetchTaskDetail, updateTask } from './task-api';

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
	moved_at: '2026-12-01T09:00:00',
	created_at: '2026-12-01T09:00:00',
	updated_at: '2026-12-01T09:00:00',
	column: { id: 'column-1', name: 'A Fazer', status: 'todo' },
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

const patch = {
	title: 'Entregar o detalhe revisado',
	description: null,
	assignee_id: null,
	priority: 'urgent' as const,
	due_date: '2026-12-20T12:00:00.000Z',
	column_id: 'column-done',
	area_id: 'area-backend',
	technology_ids: ['tech-python']
};

describe('updateTask', () => {
	test('envia o PATCH ao BFF e lê a tarefa atualizada', async () => {
		const calls = mockFetch(() =>
			Response.json({
				...payload,
				title: patch.title,
				description: null,
				priority: 'urgent',
				column_id: 'column-done'
			})
		);

		const result = await updateTask('task-1', patch);

		expect(calls).toHaveLength(1);
		expect(calls[0].url).toBe('/api/boards/tasks/task-1');
		expect(calls[0].init.method).toBe('PATCH');
		expect(header(calls[0].init, 'content-type')).toBe('application/json');
		expect(JSON.parse(String(calls[0].init.body))).toEqual(patch);
		expect(result.ok).toBe(true);
		if (result.ok) {
			expect(result.task.title).toBe('Entregar o detalhe revisado');
			expect(result.task.column_id).toBe('column-done');
			expect(result.task.priority).toBe('urgent');
		}
	});

	test('traduz a falta de permissão em mensagem clara', async () => {
		mockFetch(() => Response.json({ detail: 'sem permissão' }, { status: 403 }));

		const result = await updateTask('task-1', patch);

		expect(result).toEqual({
			ok: false,
			error: 'Você não tem permissão para editar esta tarefa.'
		});
	});

	test('mostra a validação do backend sem o prefixo do pydantic', async () => {
		mockFetch(() =>
			Response.json(
				{
					detail: [
						{
							type: 'value_error',
							loc: ['body', 'title'],
							msg: 'Value error, O título da tarefa não pode ser removido.'
						}
					]
				},
				{ status: 422 }
			)
		);

		const result = await updateTask('task-1', patch);

		expect(result).toEqual({
			ok: false,
			error: 'O título da tarefa não pode ser removido.'
		});
	});

	test('avisa quando a tarefa não existe mais', async () => {
		mockFetch(() => Response.json({ detail: 'Tarefa não encontrada' }, { status: 404 }));

		expect(await updateTask('task-1', patch)).toEqual({
			ok: false,
			error: 'Esta tarefa não existe mais.'
		});
	});

	test('recusa resposta de sucesso sem a tarefa', async () => {
		mockFetch(() => Response.json({ id: 'task-1' }));

		const result = await updateTask('task-1', patch);

		expect(result.ok).toBe(false);
		if (!result.ok) expect(result.error).toContain('sem os dados da tarefa');
	});

	test('devolve erro de conexão sem derrubar o formulário', async () => {
		globalThis.fetch = (async () => {
			throw new TypeError('network');
		}) as unknown as typeof globalThis.fetch;

		const result = await updateTask('task-1', patch);

		expect(result.ok).toBe(false);
		if (!result.ok) expect(result.error).toContain('Não foi possível conectar');
	});
});
