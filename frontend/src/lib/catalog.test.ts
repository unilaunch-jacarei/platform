import { afterEach, describe, expect, test } from 'bun:test';
import { fetchInterestAreas, searchTechnologies } from './catalog';

const originalFetch = globalThis.fetch;

afterEach(() => {
	globalThis.fetch = originalFetch;
});

describe('catálogo da Tarefa', () => {
	test('lê as áreas de interesse ignorando itens inválidos', async () => {
		globalThis.fetch = (async () =>
			Response.json([
				{ id: 'area-backend', name: 'Backend', code: 'backend' },
				{ id: 'sem-nome' },
				null
			])) as unknown as typeof globalThis.fetch;

		expect(await fetchInterestAreas()).toEqual([{ id: 'area-backend', name: 'Backend' }]);
	});

	test('busca tecnologias por texto e normaliza a resposta', async () => {
		let requested = '';
		globalThis.fetch = (async (input: RequestInfo | URL) => {
			requested = String(input);
			return Response.json([
				{ id: 'tech-python', name: 'Python' },
				{ id: 'sem-nome' }
			]);
		}) as unknown as typeof globalThis.fetch;

		expect(await searchTechnologies('  PY  ')).toEqual([{ id: 'tech-python', name: 'Python' }]);
		expect(requested).toBe('/api/boards/catalog/technologies?q=PY');
	});

	test('não busca quando o texto está vazio e devolve vazio em falha', async () => {
		let calls = 0;
		globalThis.fetch = (async () => {
			calls += 1;
			throw new TypeError('network');
		}) as unknown as typeof globalThis.fetch;

		expect(await searchTechnologies('   ')).toEqual([]);
		expect(await fetchInterestAreas()).toEqual([]);
		expect(await searchTechnologies('spring')).toEqual([]);
		expect(calls).toBe(2);
	});
});
