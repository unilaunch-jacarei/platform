import { afterEach, describe, expect, test } from 'bun:test';
import {
	createTaskComment,
	deleteTaskComment,
	fetchTaskComments,
	updateTaskComment
} from './task-comments-api';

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
	id: 'comment-1',
	task_id: 'task-1',
	parent_id: null,
	parent: null,
	mentions: [],
	content: 'Oi',
	content_html: '<p>Oi</p>',
	author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
	is_own: true,
	is_edited: false,
	edited_at: null,
	created_at: '2026-12-13T10:00:00',
	updated_at: '2026-12-13T10:00:00'
};

function body(init: RequestInit): unknown {
	return JSON.parse(String(init.body));
}

describe('fetchTaskComments', () => {
	test('lista os comentários na rota do BFF', async () => {
		const calls = mockFetch(() => Response.json([payload]));

		const comments = await fetchTaskComments('task-1');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/comments');
		expect(comments?.map((comment) => comment.id)).toEqual(['comment-1']);
	});

	test('devolve null quando o backend responde erro', async () => {
		mockFetch(() => Response.json({ detail: 'Tarefa não encontrada' }, { status: 404 }));

		expect(await fetchTaskComments('task-1')).toBeNull();
	});

	test('devolve null quando a conexão falha', async () => {
		globalThis.fetch = (async () => {
			throw new TypeError('network');
		}) as unknown as typeof globalThis.fetch;

		expect(await fetchTaskComments('task-1')).toBeNull();
	});
});

describe('createTaskComment', () => {
	test('envia o markdown cru para a rota da tarefa', async () => {
		const calls = mockFetch(() => Response.json(payload, { status: 201 }));

		const result = await createTaskComment('task-1', '**oi**\n\n- um');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/comments');
		expect(calls[0].init.method).toBe('POST');
		expect(body(calls[0].init)).toEqual({ content: '**oi**\n\n- um' });
		expect(result).toEqual({ ok: true, comment: expect.objectContaining({ id: 'comment-1' }) });
	});

	test('devolve a mensagem do servidor quando o texto é recusado', async () => {
		mockFetch(() =>
			Response.json(
				{ detail: [{ msg: 'Value error, O comentário pode ter no máximo 5.000 caracteres.' }] },
				{ status: 422 }
			)
		);

		const result = await createTaskComment('task-1', 'a'.repeat(5001));

		expect(result.ok).toBe(false);
		if (result.ok) throw new Error('esperava falha');
		expect(result.error).toBe('O comentário pode ter no máximo 5.000 caracteres.');
	});

	test('explica a falta de permissão de escrita', async () => {
		mockFetch(() => Response.json({ error: 'proibido' }, { status: 403 }));

		const result = await createTaskComment('task-1', 'Oi');

		if (result.ok) throw new Error('esperava falha');
		expect(result.error).toBe('Você não tem permissão para comentar nesta tarefa.');
	});

	test('avisa quando a resposta não traz o comentário', async () => {
		mockFetch(() => Response.json({ id: 'comment-1' }, { status: 201 }));

		const result = await createTaskComment('task-1', 'Oi');

		if (result.ok) throw new Error('esperava falha');
		expect(result.error).toContain('sem os dados do comentário');
	});

	test('envia a Resposta de tarefa com o comentário de topo', async () => {
		const calls = mockFetch(() =>
			Response.json(
				{
					...payload,
					parent_id: 'comment-0',
					parent: {
						id: 'comment-0',
						author: { id: 'user-2', nome: 'Bruno', email: 'bruno@example.com' }
					}
				},
				{ status: 201 }
			)
		);

		const result = await createTaskComment('task-1', 'Concordo', 'comment-0');

		expect(body(calls[0].init)).toEqual({ content: 'Concordo', parent_id: 'comment-0' });
		if (!result.ok) throw new Error('esperava sucesso');
		expect(result.comment.parent?.author?.nome).toBe('Bruno');
	});
});

describe('updateTaskComment', () => {
	test('edita pelo PATCH a rota do comentário', async () => {
		const calls = mockFetch(() => Response.json({ ...payload, content: 'Editado' }));

		const result = await updateTaskComment('task-1', 'comment-1', 'Editado');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/comments/comment-1');
		expect(calls[0].init.method).toBe('PATCH');
		expect(body(calls[0].init)).toEqual({ content: 'Editado' });
		expect(result.ok).toBe(true);
	});

	test('explica quando o comentário não é do autor', async () => {
		mockFetch(() => Response.json({ error: 'proibido' }, { status: 403 }));

		const result = await updateTaskComment('task-1', 'comment-1', 'Editado');

		if (result.ok) throw new Error('esperava falha');
		expect(result.error).toBe('Você só pode editar os seus comentários.');
	});
});

describe('deleteTaskComment', () => {
	test('apaga pelo DELETE e aceita a resposta sem corpo', async () => {
		const calls = mockFetch(() => new Response(null, { status: 204 }));

		const result = await deleteTaskComment('task-1', 'comment-1');

		expect(calls[0].url).toBe('/api/boards/tasks/task-1/comments/comment-1');
		expect(calls[0].init.method).toBe('DELETE');
		expect(result).toEqual({ ok: true });
	});

	test('avisa quando o comentário já não existe', async () => {
		mockFetch(() => Response.json({ error: 'nao encontrado' }, { status: 404 }));

		const result = await deleteTaskComment('task-1', 'comment-1');

		if (result.ok) throw new Error('esperava falha');
		expect(result.error).toBe('Este comentário não existe mais.');
	});
});
