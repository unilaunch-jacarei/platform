import { describe, expect, test } from 'bun:test';
import { backendError, UUID_PATTERN } from './errors.ts';

describe('UUID_PATTERN', () => {
	test('aceita UUID v4 e rejeita lixo', () => {
		expect(UUID_PATTERN.test('3f2b9c1e-8a7d-4c6b-9e1f-2a3b4c5d6e7f')).toBe(true);
		expect(UUID_PATTERN.test('../../etc/passwd')).toBe(false);
		expect(UUID_PATTERN.test('')).toBe(false);
	});
});

describe('backendError', () => {
	test('usa a mensagem do backend quando existe', async () => {
		const response = new Response(JSON.stringify({ error: 'Vaga não encontrada' }), {
			status: 404
		});
		expect(await backendError(response, 'Falha.')).toBe('Vaga não encontrada');
	});

	test('cai um nível para detail e depois para a mensagem genérica', async () => {
		expect(
			await backendError(new Response(JSON.stringify({ detail: 'detalhe' }), { status: 400 }), 'Falha.')
		).toBe('detalhe');
		expect(
			await backendError(new Response('sem json', { status: 400 }), 'Falha.')
		).toBe('Falha.');
		expect(
			await backendError(new Response('sem json', { status: 401 }), 'Falha.')
		).toBe('Sua sessão expirou ou você não tem permissão para esta ação.');
		expect(
			await backendError(new Response('sem json', { status: 503 }), 'Falha.')
		).toBe('Falha. Tente novamente em instantes.');
	});

	test('overrides por status têm precedência', async () => {
		const response = new Response(JSON.stringify({ error: 'conflito' }), { status: 409 });
		expect(await backendError(response, 'Falha.', { 409: 'Você já se candidatou a esta Vaga.' }))
			.toBe('Você já se candidatou a esta Vaga.');
	});
});
