import { afterEach, describe, expect, test } from 'bun:test';
import {
	createComment,
	createReply,
	fetchComments,
	setCommentLiked,
	setPostLiked,
	setPostSaved
} from './social-api';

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

const postPayload = {
	id: 'post-1',
	content: 'Olá',
	created_at: '2026-12-06T12:00:00Z',
	post_type: 'status',
	author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' }
};

const commentPayload = {
	id: 'comment-1',
	post_id: 'post-1',
	content: 'Oi',
	created_at: '2026-12-06T12:00:00Z',
	author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' }
};

function jsonResponse(payload: unknown, status = 200): Response {
	return Response.json(payload, { status });
}

function header(init: RequestInit, name: string): string | null {
	return new Headers(init.headers).get(name);
}

describe('social-api', () => {
	test('setPostLiked usa DELETE ao descurtir e POST ao curtir', async () => {
		const calls = mockFetch(() => jsonResponse(postPayload));

		const liked = await setPostLiked('post-1', true);
		await setPostLiked('post-1', false);

		expect(calls.map((call) => call.init.method)).toEqual(['DELETE', 'POST']);
		expect(calls[0].url).toBe('/api/posts/post-1/like');
		expect(liked?.id).toBe('post-1');
	});

	test('setPostSaved alterna o método', async () => {
		const calls = mockFetch(() => jsonResponse(postPayload));

		await setPostSaved('post-1', false);
		await setPostSaved('post-1', true);

		expect(calls.map((call) => call.init.method)).toEqual(['POST', 'DELETE']);
		expect(calls[0].url).toBe('/api/posts/post-1/bookmark');
	});

	test('fetchComments monta a query com limite e cursor', async () => {
		const calls = mockFetch(() =>
			jsonResponse({ items: [commentPayload], next_cursor: null, has_more: false })
		);

		const first = await fetchComments('post-1');
		const second = await fetchComments('post-1', 'abc');

		expect(calls[0].url).toBe('/api/posts/post-1/comments?limit=20');
		expect(calls[1].url).toBe('/api/posts/post-1/comments?limit=20&cursor=abc');
		expect(first?.items).toHaveLength(1);
		expect(second?.has_more).toBe(false);
	});

	test('createComment envia JSON', async () => {
		const calls = mockFetch(() => jsonResponse(commentPayload, 201));

		const created = await createComment('post-1', 'Oi');

		expect(calls[0].init.method).toBe('POST');
		expect(calls[0].url).toBe('/api/posts/post-1/comments');
		expect(header(calls[0].init, 'content-type')).toBe('application/json');
		expect(calls[0].init.body).toBe(JSON.stringify({ content: 'Oi' }));
		expect(created?.id).toBe('comment-1');
	});

	test('createReply usa a rota de resposta', async () => {
		const calls = mockFetch(() => jsonResponse(commentPayload, 201));

		await createReply('post-1', 'comment-1', 'Resposta');

		expect(calls[0].url).toBe('/api/posts/post-1/comments/comment-1/reply');
	});

	test('setCommentLiked alterna o método', async () => {
		const calls = mockFetch(() => jsonResponse(commentPayload));

		await setCommentLiked('comment-1', false);
		await setCommentLiked('comment-1', true);

		expect(calls.map((call) => call.init.method)).toEqual(['POST', 'DELETE']);
		expect(calls[0].url).toBe('/api/comments/comment-1/like');
	});

	test('devolve null em falha, JSON inválido ou erro de rede', async () => {
		mockFetch(() => jsonResponse({ error: 'x' }, 500));
		expect(await setPostLiked('post-1', false)).toBeNull();

		mockFetch(() => new Response('não é json', { status: 200 }));
		expect(await setPostLiked('post-1', false)).toBeNull();

		globalThis.fetch = (async () => {
			throw new Error('network');
		}) as unknown as typeof globalThis.fetch;
		expect(await setPostLiked('post-1', false)).toBeNull();
	});
});
