import { expect, test } from 'bun:test';
import { mensagemDoBackend } from './mensagem.ts';

function resposta(body: unknown, status = 400): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

test('prefere a mensagem de erro do backend', async () => {
	expect(await mensagemDoBackend(resposta({ error: 'Senha atual incorreta' }), 'falhou')).toBe(
		'Senha atual incorreta'
	);
});

test('aceita detail textual e lista de validação', async () => {
	expect(await mensagemDoBackend(resposta({ detail: 'Curso inválido' }), 'falhou')).toBe(
		'Curso inválido'
	);
	expect(
		await mensagemDoBackend(
			resposta({ detail: [{ msg: 'Campo obrigatório' }, { msg: 'Semestre inválido' }] }),
			'falhou'
		)
	).toBe('Campo obrigatório Semestre inválido');
});

test('cai no fallback quando não há JSON ou mensagem reconhecida', async () => {
	expect(await mensagemDoBackend(new Response('sem json', { status: 502 }), 'falhou')).toBe(
		'falhou'
	);
	expect(await mensagemDoBackend(resposta({ detail: [{ loc: ['email'] }] }), 'falhou')).toBe(
		'falhou'
	);
});
