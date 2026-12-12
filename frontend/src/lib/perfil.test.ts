import { expect, test } from 'bun:test';
import { lerValoresPerfil, parsePerfil, payloadPerfil, validarPerfil } from './perfil';

test('lê o Perfil completo com curso e dados acadêmicos', () => {
	const perfil = parsePerfil({
		id: 'u1',
		nome: 'Ana Souza',
		email: 'ana@example.com',
		curso: { id: 'c1', nome: 'Engenharia de Software' },
		semestre: 4,
		bio: 'Construindo coisas úteis.',
		created_at: '2026-01-01T12:00:00Z'
	});

	expect(perfil).toMatchObject({
		id: 'u1',
		nome: 'Ana Souza',
		email: 'ana@example.com',
		curso: { id: 'c1', nome: 'Engenharia de Software' },
		semestre: 4,
		bio: 'Construindo coisas úteis.'
	});
});

test('trata curso nulo e campos ausentes como dados acadêmicos vazios', () => {
	const perfil = parsePerfil({ id: 'u1', email: 'ana@example.com', curso: null });

	expect(perfil).toEqual({
		id: 'u1',
		nome: '',
		email: 'ana@example.com',
		curso: null,
		semestre: null,
		bio: null
	});
});

test('descarta curso malformado, semestre fora da faixa e bio de outro tipo', () => {
	const perfil = parsePerfil({
		id: 'u1',
		nome: 'Ana',
		email: 'ana@example.com',
		curso: { id: 'c1' },
		semestre: 13,
		bio: 42
	});

	expect(perfil?.curso).toBeNull();
	expect(perfil?.semestre).toBeNull();
	expect(perfil?.bio).toBeNull();
});

test('recusa payload sem identificador ou e-mail', () => {
	expect(parsePerfil(null)).toBeNull();
	expect(parsePerfil([])).toBeNull();
	expect(parsePerfil({ email: 'ana@example.com' })).toBeNull();
	expect(parsePerfil({ id: 'u1' })).toBeNull();
});

test('lê os valores do formulário preservando o texto do curso', () => {
	const form = new FormData();
	form.set('nome', '  Ana Souza  ');
	form.set('curso_id', 'c1');
	form.set('curso_nome', 'nome digitado');
	form.set('curso_nome_display', 'Engenharia de Software');
	form.set('semestre', '4');
	form.set('bio', '  Olá  ');

	expect(lerValoresPerfil(form)).toEqual({
		nome: 'Ana Souza',
		curso_id: 'c1',
		curso_nome: 'Engenharia de Software',
		semestre: '4',
		bio: 'Olá'
	});
});

test('valida nome obrigatório, curso do catálogo, semestre e bio', () => {
	expect(validarPerfil({ nome: '', curso_id: '', curso_nome: '', semestre: '', bio: '' })).toEqual({
		nome: 'Informe seu nome.'
	});
	expect(
		validarPerfil({
			nome: 'a'.repeat(256),
			curso_id: '',
			curso_nome: '',
			semestre: '',
			bio: ''
		})
	).toEqual({ nome: 'O nome pode ter no máximo 255 caracteres.' });
	expect(
		validarPerfil({
			nome: 'Ana',
			curso_id: '',
			curso_nome: 'Curso digitado',
			semestre: '',
			bio: ''
		})
	).toEqual({ curso: 'Selecione um curso do catálogo aprovado.' });
	expect(
		validarPerfil({ nome: 'Ana', curso_id: 'c1', curso_nome: '', semestre: '13', bio: '' })
	).toEqual({ semestre: 'O semestre deve estar entre 1 e 12.' });
	expect(
		validarPerfil({ nome: 'Ana', curso_id: '', curso_nome: '', semestre: '0', bio: '' })
	).toEqual({ semestre: 'O semestre deve estar entre 1 e 12.' });
	expect(
		validarPerfil({ nome: 'Ana', curso_id: '', curso_nome: '', semestre: '', bio: 'a'.repeat(501) })
	).toEqual({ bio: 'A bio pode ter no máximo 500 caracteres.' });
});

test('aceita formulário válido e converte vazios em nulos', () => {
	expect(validarPerfil({ nome: 'Ana', curso_id: '', curso_nome: '', semestre: '', bio: '' })).toEqual({});
	expect(
		payloadPerfil({ nome: '  Ana  ', curso_id: 'c1', curso_nome: 'Curso', semestre: '4', bio: '  oi  ' })
	).toEqual({ nome: 'Ana', curso_id: 'c1', semestre: 4, bio: 'oi' });
	expect(
		payloadPerfil({ nome: 'Ana', curso_id: '', curso_nome: '', semestre: '', bio: '' })
	).toEqual({ nome: 'Ana', curso_id: null, semestre: null, bio: null });
});
