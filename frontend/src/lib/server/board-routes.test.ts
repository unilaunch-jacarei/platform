import { describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';

const ROUTES = [
	'api/boards/tasks/[id]/+server.ts',
	'api/boards/catalog/areas/+server.ts',
	'api/boards/catalog/technologies/+server.ts'
];

describe('rotas de quadro', () => {
	test('todas encaminham o IP assinado do cliente', () => {
		for (const route of ROUTES) {
			const source = readFileSync(new URL(`../../routes/${route}`, import.meta.url), 'utf8');
			expect(source).toContain('clientIpHeaders(getClientAddress()');
		}
	});

	test('todas usam o proxy autenticado e não expõem cache público', () => {
		for (const route of ROUTES) {
			const source = readFileSync(new URL(`../../routes/${route}`, import.meta.url), 'utf8');
			expect(source).toContain('forwardJson');
			expect(source).toContain('locals.token');
			expect(source).not.toContain('max-age');
		}
	});
});
