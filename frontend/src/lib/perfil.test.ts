import { expect, test } from 'bun:test';
import {
	deslocarEnquadramento,
	ENQUADRAMENTO_PADRAO,
	imagemDePerfilSrcset,
	imagemDePerfilUrl,
	lerValoresPerfil,
	MAX_IMAGEM_BYTES,
	parsePerfil,
	payloadPerfil,
	recorteQuadrado,
	validarImagemDePerfil,
	validarPerfil
} from './perfil';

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
		bio: null,
		imagem: null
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

test('lê a versão da imagem de perfil e ignora versão ausente ou vazia', () => {
	expect(
		parsePerfil({
			id: 'u1',
			email: 'ana@example.com',
			imagem: { versao: 'abc-123', atualizado_em: '2026-12-13T10:00:00Z' }
		})?.imagem
	).toEqual({ versao: 'abc-123' });
	expect(parsePerfil({ id: 'u1', email: 'ana@example.com', imagem: { versao: '' } })?.imagem).toBeNull();
	expect(parsePerfil({ id: 'u1', email: 'ana@example.com', imagem: 'foto.png' })?.imagem).toBeNull();
});

test('monta a URL da variante pela versão e pelo tamanho', () => {
	expect(imagemDePerfilUrl('abc 123', 64)).toBe('/api/perfil/imagem/64?v=abc%20123');
	expect(imagemDePerfilUrl('abc-123', 512)).toBe('/api/perfil/imagem/512?v=abc-123');
	expect(imagemDePerfilSrcset('abc-123')).toBe(
		'/api/perfil/imagem/64?v=abc-123 64w, /api/perfil/imagem/128?v=abc-123 128w, /api/perfil/imagem/512?v=abc-123 512w'
	);
});

test('valida formato e tamanho da imagem antes do envio', () => {
	expect(validarImagemDePerfil(null)).toBe('Escolha uma imagem.');
	expect(validarImagemDePerfil({ type: 'image/gif', size: 1024 })).toBe(
		'Envie uma imagem JPEG, PNG ou WebP.'
	);
	expect(validarImagemDePerfil({ type: 'image/png', size: MAX_IMAGEM_BYTES + 1 })).toBe(
		'A imagem deve ter no máximo 2 MB.'
	);
	expect(validarImagemDePerfil({ type: 'image/png', size: 0 })).toBe('O arquivo está vazio.');
	for (const type of ['image/jpeg', 'image/png', 'image/webp', 'IMAGE/PNG']) {
		expect(validarImagemDePerfil({ type, size: 1024 })).toBeNull();
	}
	expect(validarImagemDePerfil({ type: 'image/webp', size: MAX_IMAGEM_BYTES })).toBeNull();
});

test('recorta o quadrado central de uma imagem em paisagem ou retrato', () => {
	expect(recorteQuadrado(300, 100)).toEqual({ x: 100, y: 0, lado: 100 });
	expect(recorteQuadrado(100, 300)).toEqual({ x: 0, y: 100, lado: 100 });
	expect(recorteQuadrado(200, 200)).toEqual({ x: 0, y: 0, lado: 200 });
	expect(recorteQuadrado(0, 100)).toEqual({ x: 0, y: 0, lado: 0 });
	expect(recorteQuadrado(Number.NaN, 100)).toEqual({ x: 0, y: 0, lado: 0 });
	expect(recorteQuadrado(300, 100)).toEqual(
		recorteQuadrado(300, 100, ENQUADRAMENTO_PADRAO)
	);
});

test('enquadra o recorte pelo zoom e pelo deslocamento', () => {
	expect(recorteQuadrado(300, 100, { deslocamentoX: 1, deslocamentoY: 0, zoom: 1 })).toEqual({
		x: 200,
		y: 0,
		lado: 100
	});
	expect(recorteQuadrado(300, 100, { deslocamentoX: -1, deslocamentoY: 0, zoom: 1 })).toEqual({
		x: 0,
		y: 0,
		lado: 100
	});
	expect(recorteQuadrado(300, 100, { deslocamentoX: 0, deslocamentoY: 0, zoom: 2 })).toEqual({
		x: 125,
		y: 25,
		lado: 50
	});
	expect(recorteQuadrado(200, 200, { deslocamentoX: 1, deslocamentoY: 1, zoom: 1 })).toEqual({
		x: 0,
		y: 0,
		lado: 200
	});
	expect(recorteQuadrado(300, 100, { deslocamentoX: 5, deslocamentoY: 0, zoom: 1 })).toEqual(
		recorteQuadrado(300, 100, { deslocamentoX: 1, deslocamentoY: 0, zoom: 1 })
	);
});

test('ignora zoom e deslocamento fora da faixa', () => {
	expect(
		recorteQuadrado(300, 100, {
			deslocamentoX: Number.NaN,
			deslocamentoY: Number.NaN,
			zoom: Number.NaN
		})
	).toEqual({ x: 100, y: 0, lado: 100 });
	expect(recorteQuadrado(300, 100, { deslocamentoX: 0, deslocamentoY: 0, zoom: 0 })).toEqual({
		x: 100,
		y: 0,
		lado: 100
	});
	expect(
		recorteQuadrado(300, 100, { deslocamentoX: 0, deslocamentoY: 0, zoom: 1000 })
	).toEqual({ x: 149, y: 49, lado: 1 });
});

test('arrasta o enquadramento em fração da prévia', () => {
	expect(
		deslocarEnquadramento({ deslocamentoX: 0, deslocamentoY: 0, zoom: 2 }, 50, 0, 100)
	).toEqual({ deslocamentoX: 1, deslocamentoY: 0, zoom: 2 });

	const movido = deslocarEnquadramento(
		{ deslocamentoX: 0, deslocamentoY: 0, zoom: 2 },
		-20,
		10,
		100
	);
	expect(movido.deslocamentoX).toBeCloseTo(-0.4);
	expect(movido.deslocamentoY).toBeCloseTo(0.2);
	expect(movido.zoom).toBe(2);

	expect(
		deslocarEnquadramento({ deslocamentoX: 0.9, deslocamentoY: -0.9, zoom: 2 }, 20, -20, 100)
	).toEqual({ deslocamentoX: 1, deslocamentoY: -1, zoom: 2 });
	expect(
		deslocarEnquadramento({ deslocamentoX: 0, deslocamentoY: 0, zoom: 2 }, 10, 10, 0)
	).toEqual({ deslocamentoX: 0, deslocamentoY: 0, zoom: 2 });
});

test('monta o srcset com as variantes úteis ao tamanho exibido', () => {
	expect(imagemDePerfilSrcset('abc-123', 64)).toBe(
		'/api/perfil/imagem/64?v=abc-123 64w, /api/perfil/imagem/128?v=abc-123 128w'
	);
	expect(imagemDePerfilSrcset('abc-123', 128)).toBe(
		'/api/perfil/imagem/128?v=abc-123 128w, /api/perfil/imagem/512?v=abc-123 512w'
	);
});
