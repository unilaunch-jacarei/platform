import { expect, test } from 'bun:test';
import { groupAtividadeBursts, parseActivityFeed } from './atividade';
import {
	MAX_SOCIAL_CONTENT,
	buildCommentTree,
	mergeSocialFeed,
	normalizeSocialContent,
	parseSocialComments,
	parseSocialPosts,
	postPermalink,
	removeCommentSubtree,
	socialCharCount,
	socialFilterForTab,
	validateCommentContent,
	validatePostContent
} from './social';

const author = {
	id: 'u1',
	nome: 'Ana',
	email: 'ana@example.com',
	papel_conta: 'gerente',
	cosmeticos_equipados: {
		moldura: {
			id: 'c1',
			slug: 'neon-violeta',
			nome: 'Neon Violeta',
			raridade: 'comum',
			token_key: 'neon-violeta',
			categoria: 'moldura'
		},
		capa: null,
		efeito: null,
		titulo: null
	}
};

const postPayload = {
	id: 'p1',
	author,
	board: { id: 'b1', title: 'Projeto Alfa' },
	content: 'Olá\ncomunidade',
	created_at: '2026-12-21T12:00:00Z',
	updated_at: '2026-12-21T12:00:00Z',
	likes_count: 3,
	saves_count: 2,
	comments_count: 4,
	liked: true,
	saved: false,
	can_delete: true
};

const commentPayload = (overrides: Record<string, unknown> = {}) => ({
	id: 'k1',
	post_id: 'p1',
	parent_id: null,
	author,
	content: 'Comentário',
	created_at: '2026-12-21T12:00:00Z',
	updated_at: '2026-12-21T12:00:00Z',
	can_delete: true,
	...overrides
});

const activityEntry = (id: string, createdAt: string) => {
	const feed = parseActivityFeed({
		items: [
			{
				id,
				source: 'projeto',
				action: 'created',
				board_id: 'b1',
				board_title: 'Projeto Alfa',
				task_id: `t-${id}`,
				task_title: 'Tarefa',
				actor: { id: 'u2', nome: 'Beto', email: 'beto@example.com' },
				created_at: createdAt
			}
		]
	});
	return groupAtividadeBursts(feed ?? []);
};

test('normaliza, conta caracteres e valida conteúdo de publicação e comentário', () => {
	expect(normalizeSocialContent('  Olá\r\nmundo\r  ')).toBe('Olá\nmundo');
	expect(socialCharCount('  Olá  ')).toBe(3);
	expect(socialCharCount('😀😀')).toBe(2);
	expect(MAX_SOCIAL_CONTENT).toBe(500);

	expect(validatePostContent('   ')).toEqual({
		ok: false,
		error: 'Escreva algo para publicar.'
	});
	expect(validatePostContent('x'.repeat(501))).toEqual({
		ok: false,
		error: 'A publicação pode ter no máximo 500 caracteres.'
	});
	expect(validatePostContent('x'.repeat(500))).toEqual({
		ok: true,
		value: 'x'.repeat(500)
	});
	expect(validatePostContent('  Olá  ')).toEqual({ ok: true, value: 'Olá' });
	expect(validateCommentContent('')).toEqual({
		ok: false,
		error: 'Escreva um comentário.'
	});
	expect(validateCommentContent('x'.repeat(501))).toEqual({
		ok: false,
		error: 'O comentário pode ter no máximo 500 caracteres.'
	});
});

test('interpreta publicações do backend sem expor email e ordena por data', () => {
	const parsed = parseSocialPosts({
		items: [
			{ ...postPayload, id: 'p0', created_at: '2026-12-21T10:00:00Z' },
			postPayload,
			null,
			{ id: 'ruim', content: 'sem autor', created_at: '2026-12-21T12:00:00Z' }
		]
	});
	expect(parsed).not.toBeNull();
	expect(parsed!.map((post) => post.id)).toEqual(['p1', 'p0']);
	const post = parsed![0];
	expect(post.content).toBe('Olá\ncomunidade');
	expect(post.author.id).toBe('u1');
	expect(post.author.nome).toBe('Ana');
	expect(post.author.papelConta).toBe('gerente');
	expect(post.author.cosmeticosEquipados.moldura?.tokenKey).toBe('neon-violeta');
	expect(post.author.cosmeticosEquipados.capa).toBeNull();
	expect('email' in post.author).toBe(false);
	expect(post.board).toEqual({ id: 'b1', title: 'Projeto Alfa' });
	expect(post.likesCount).toBe(3);
	expect(post.savesCount).toBe(2);
	expect(post.commentsCount).toBe(4);
	expect(post.liked).toBe(true);
	expect(post.saved).toBe(false);
	expect(post.canDelete).toBe(true);

	expect(parseSocialPosts({ items: [] })).toEqual([]);
	expect(parseSocialPosts({ items: 'nada' })).toBeNull();
	expect(parseSocialPosts(null)).toBeNull();
});

test('interpreta comentários e monta árvore de threads ordenada', () => {
	const parsed = parseSocialComments([
		commentPayload({ id: 'k3', parent_id: 'k1', created_at: '2026-12-21T12:03:00Z' }),
		commentPayload({ id: 'k1', created_at: '2026-12-21T12:01:00Z' }),
		commentPayload({
			id: 'k2',
			parent_id: 'k1',
			created_at: '2026-12-21T12:02:00Z',
			author: { ...author, id: 'u2', nome: 'Beto' }
		}),
		commentPayload({ id: 'k4', parent_id: 'inexistente', created_at: '2026-12-21T12:04:00Z' }),
		{ id: 'ruim' }
	]);
	expect(parsed).not.toBeNull();
	expect(parsed!.map((comment) => comment.id)).toEqual(['k1', 'k2', 'k3', 'k4']);
	expect(parsed![0].author.nome).toBe('Ana');
	expect('email' in parsed![0].author).toBe(false);

	const tree = buildCommentTree(parsed!);
	// k4 tem pai desconhecido e sobe para a raiz como fallback defensivo.
	expect(tree.map((node) => node.comment.id)).toEqual(['k1', 'k4']);
	expect(tree[0].replies.map((node) => node.comment.id)).toEqual(['k2', 'k3']);
	expect(tree[0].replies[0].comment.author.nome).toBe('Beto');

	expect(parseSocialComments({ items: parsed!.map((c) => ({ id: c.id })) })).not.toBeNull();
	expect(parseSocialComments(null)).toBeNull();
});

test('mescla publicações e ActivityCard conforme a aba, da mais recente para a mais antiga', () => {
	const post = parseSocialPosts({ items: [postPayload] })![0];
	const olderPost = parseSocialPosts({
		items: [{ ...postPayload, id: 'p0', created_at: '2026-12-21T10:00:00Z' }]
	})![0];
	const activity = activityEntry('a1', '2026-12-21T11:00:00Z');

	const tudo = mergeSocialFeed([post, olderPost], activity, 'tudo');
	expect(tudo.map((entry) => entry.id)).toEqual(['post:p1', 'a1', 'post:p0']);
	expect(tudo[0].kind).toBe('post');
	expect(tudo[1].kind).toBe('activity');

	const publicacoes = mergeSocialFeed([post, olderPost], activity, 'publicacoes');
	expect(publicacoes.map((entry) => entry.id)).toEqual(['post:p1', 'post:p0']);

	const salvos = mergeSocialFeed([post], activity, 'salvos');
	expect(salvos.map((entry) => entry.id)).toEqual(['post:p1']);

	const entregas = mergeSocialFeed([post], activity, 'entregas');
	expect(entregas.map((entry) => entry.id)).toEqual(['a1']);

	const seguindo = mergeSocialFeed([post], activity, 'seguindo');
	expect(seguindo.map((entry) => entry.id)).toEqual(['post:p1', 'a1']);
});

test('remove comentário e respostas descendentes em cascata local', () => {
	const comments = parseSocialComments([
		commentPayload({ id: 'k1' }),
		commentPayload({ id: 'k2', parent_id: 'k1' }),
		commentPayload({ id: 'k3', parent_id: 'k2' }),
		commentPayload({ id: 'k4' })
	])!;
	expect(removeCommentSubtree(comments, 'k2').map((c) => c.id)).toEqual(['k1', 'k4']);
	expect(removeCommentSubtree(comments, 'k1').map((c) => c.id)).toEqual(['k4']);
});

test('mapeia abas para filtros do backend social', () => {
	expect(socialFilterForTab('tudo')).toBe('tudo');
	expect(socialFilterForTab('seguindo')).toBe('seguindo');
	expect(socialFilterForTab('publicacoes')).toBe('publicacoes');
	expect(socialFilterForTab('salvos')).toBe('salvos');
	expect(socialFilterForTab('entregas')).toBeNull();
});

test('gera permalink estável para compartilhar publicação', () => {
	expect(postPermalink('p1', 'https://app.unilaunch.org')).toBe(
		'https://app.unilaunch.org/?aba=publicacoes#post-p1'
	);
	expect(postPermalink('p 1', 'https://app.unilaunch.org/')).toBe(
		'https://app.unilaunch.org/?aba=publicacoes#post-p%201'
	);
});
