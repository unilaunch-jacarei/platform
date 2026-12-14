import { describe, expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';

const ROTA = 'api/perfil/imagem/[tamanho]/+server.ts';

function fonte(): string {
	return readFileSync(new URL(`../../routes/${ROTA}`, import.meta.url), 'utf8');
}

describe('entrega da imagem de perfil', () => {
	test('exige sessão e encaminha o IP assinado do cliente', () => {
		const source = fonte();
		expect(source).toContain('locals.token');
		expect(source).toContain('clientIpHeaders(getClientAddress()');
	});

	test('limita os tamanhos às variantes WebP geradas pelo servidor', () => {
		expect(fonte()).toContain('TAMANHOS_IMAGEM');
	});

	test('responde com cache longo, ETag e nosniff', () => {
		const source = fonte();
		expect(source).toContain('CACHE_LONGO');
		expect(source).toContain('if-none-match');
		expect(source).toContain('etag');
		expect(source).toContain("'x-content-type-options': 'nosniff'");
	});

	test('entrega a variante pela versão exposta na identidade do Autor', () => {
		const source = fonte();
		expect(source).toContain("searchParams.get('v')");
		expect(source).toContain('/api/v1/usuarios/imagem/');
	});
});
