import { afterEach, describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';
import { fetchMarkdownPreview, parseMarkdownPreview } from './markdown';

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

describe('parseMarkdownPreview', () => {
	test('lê o HTML renderizado pelo servidor', () => {
		expect(parseMarkdownPreview({ html: '<p><strong>oi</strong></p>' })).toBe(
			'<p><strong>oi</strong></p>'
		);
	});

	test('trata texto vazio e payload inválido como ausência de prévia', () => {
		expect(parseMarkdownPreview({ html: null })).toBeNull();
		expect(parseMarkdownPreview({ html: '' })).toBeNull();
		expect(parseMarkdownPreview({ html: 42 })).toBeNull();
		expect(parseMarkdownPreview(null)).toBeNull();
		expect(parseMarkdownPreview('html')).toBeNull();
	});
});

describe('fetchMarkdownPreview', () => {
	test('pede a prévia na rota de markdown do BFF', async () => {
		const calls = mockFetch(() => Response.json({ html: '<ul><li>item</li></ul>' }));

		const result = await fetchMarkdownPreview('**oi**\n\n- item');

		expect(calls).toHaveLength(1);
		expect(calls[0].url).toBe('/api/markdown/preview');
		expect(calls[0].init.method).toBe('POST');
		expect(new Headers(calls[0].init.headers).get('content-type')).toBe('application/json');
		expect(calls[0].init.body).toBe(JSON.stringify({ text: '**oi**\n\n- item' }));
		expect(result).toEqual({ ok: true, html: '<ul><li>item</li></ul>' });
	});

	test('devolve erro legível quando o servidor recusa o texto', async () => {
		mockFetch(() =>
			Response.json({ detail: 'O texto pode ter no máximo 20.000 caracteres.' }, { status: 422 })
		);

		const result = await fetchMarkdownPreview('a'.repeat(20_001));

		expect(result).toEqual({
			ok: false,
			error: 'O texto pode ter no máximo 20.000 caracteres.'
		});
	});

	test('devolve erro quando o BFF não responde', async () => {
		mockFetch(() => Response.json({ error: 'não autenticado' }, { status: 401 }));

		const result = await fetchMarkdownPreview('**oi**');

		expect(result.ok).toBe(false);
	});
});

describe('rota de prévia de markdown', () => {
	test('encaminha o IP assinado do cliente', () => {
		const source = readFileSync(
			new URL('../routes/api/markdown/preview/+server.ts', import.meta.url),
			'utf8'
		);
		expect(source).toContain('clientIpHeaders(getClientAddress()');
	});
});
