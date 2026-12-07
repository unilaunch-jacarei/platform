import { describe, expect, test } from 'bun:test';
import { clientIpHeaders, forwardJson, isUuid, type BackendForwarder } from './social-proxy';

const POST_ID = '11111111-1111-4111-8111-111111111111';

function fakeRequest(method = 'POST', body?: string): Request {
	return new Request(`http://localhost/api/posts/${POST_ID}/like`, {
		method,
		body,
		headers: body ? { 'content-type': 'application/json' } : undefined
	});
}

describe('isUuid', () => {
	test('aceita UUIDs em minúsculo e maiúsculo', () => {
		expect(isUuid(POST_ID)).toBe(true);
		expect(isUuid('AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA')).toBe(true);
	});

	test('rejeita valores inválidos', () => {
		expect(isUuid(undefined)).toBe(false);
		expect(isUuid('')).toBe(false);
		expect(isUuid('pending-123')).toBe(false);
		expect(isUuid('11111111-1111-1111-1111-11111111111')).toBe(false);
	});
});

describe('forwardJson', () => {
	test('exige token', async () => {
		const response = await forwardJson(
			undefined,
			`/api/v1/posts/${POST_ID}/like`,
			fakeRequest(),
			async () => Response.json({ ok: true })
		);

		expect(response.status).toBe(401);
		expect(await response.json()).toEqual({ error: 'não autenticado' });
	});

	test('encaminha método/corpo e devolve o JSON do backend', async () => {
		const calls: { path: string; token: string; init?: RequestInit }[] = [];
		const forwarder: BackendForwarder = async (path, token, init) => {
			calls.push({ path, token, init });
			return Response.json({ id: 'post-1', liked: true }, { status: 200 });
		};

		const response = await forwardJson(
			'jwt-token',
			`/api/v1/posts/${POST_ID}/like`,
			fakeRequest('POST', '{"x":1}'),
			forwarder
		);

		expect(calls).toHaveLength(1);
		expect(calls[0].path).toBe(`/api/v1/posts/${POST_ID}/like`);
		expect(calls[0].token).toBe('jwt-token');
		expect(calls[0].init?.method).toBe('POST');
		expect(calls[0].init?.body).toBe('{"x":1}');
		expect(new Headers(calls[0].init?.headers).get('content-type')).toBe('application/json');
		expect(response.status).toBe(200);
		expect(await response.json()).toEqual({ id: 'post-1', liked: true });
		expect(response.headers.get('cache-control')).toBe('no-store');
	});

	test('encaminha os headers extras assinados', async () => {
		let captured: RequestInit | undefined;
		const forwarder: BackendForwarder = async (_path, _token, init) => {
			captured = init;
			return Response.json({ items: [] });
		};

		await forwardJson(
			'jwt',
			`/api/v1/posts/${POST_ID}/comments`,
			fakeRequest('GET'),
			forwarder,
			{ 'X-Client-IP': '203.0.113.10', 'X-Client-IP-Signature': 'assinatura' }
		);

		const headers = new Headers(captured?.headers);
		expect(headers.get('x-client-ip')).toBe('203.0.113.10');
		expect(headers.get('x-client-ip-signature')).toBe('assinatura');
	});

	test('assina o IP do cliente quando há segredo', () => {
		const headers = clientIpHeaders('203.0.113.10', 'segredo-interno');

		expect(headers['X-Client-IP']).toBe('203.0.113.10');
		expect(headers['X-Client-IP-Signature']).toHaveLength(64);
	});

	test('sem segredo não envia headers de IP', () => {
		expect(clientIpHeaders('203.0.113.10', undefined)).toEqual({});
	});

	test('não envia corpo em GET', async () => {
		let captured: RequestInit | undefined;
		const forwarder: BackendForwarder = async (_path, _token, init) => {
			captured = init;
			return Response.json({ items: [] });
		};

		await forwardJson(
			'jwt',
			`/api/v1/posts/${POST_ID}/comments?limit=20`,
			fakeRequest('GET'),
			forwarder
		);

		expect(captured?.method).toBe('GET');
		expect(captured?.body).toBeUndefined();
	});

	test('devolve 503 quando o backend falha', async () => {
		const forwarder: BackendForwarder = async () => {
			throw new Error('boom');
		};

		const response = await forwardJson(
			'jwt',
			`/api/v1/posts/${POST_ID}/like`,
			fakeRequest(),
			forwarder
		);

		expect(response.status).toBe(503);
		expect(await response.json()).toEqual({ error: 'serviço indisponível no momento' });
	});

	test('preserva status e sinaliza resposta não-JSON', async () => {
		const forwarder: BackendForwarder = async () => new Response('não é json', { status: 502 });

		const response = await forwardJson(
			'jwt',
			`/api/v1/posts/${POST_ID}/like`,
			fakeRequest(),
			forwarder
		);

		expect(response.status).toBe(502);
		expect(await response.json()).toEqual({ error: 'resposta inválida do backend' });
	});
});
