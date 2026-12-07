import { describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';

const ROUTES = [
	'api/posts/[id]/like/+server.ts',
	'api/posts/[id]/bookmark/+server.ts',
	'api/posts/[id]/comments/+server.ts',
	'api/posts/[id]/comments/[commentId]/reply/+server.ts',
	'api/comments/[id]/like/+server.ts',
	'comunidade/+page.server.ts'
];

describe('rotas sociais', () => {
	test('todas encaminham o IP assinado do cliente', () => {
		for (const route of ROUTES) {
			const source = readFileSync(new URL(`../../routes/${route}`, import.meta.url), 'utf8');
			expect(source).toContain('clientIpHeaders(getClientAddress()');
		}
	});
});
