import { describe, expect, test } from 'bun:test';
import {
	authorInitial,
	commentContentError,
	formatPostDate,
	MAX_COMMENT_CONTENT,
	MAX_POST_CONTENT,
	parseComment,
	parseCommentPage,
	parseFeedPage,
	parsePost,
	parsePostType,
	postContentError,
	postTypeLabel
} from './social';

const now = new Date('2026-12-06T12:00:00Z');
const ago = (seconds: number) => new Date(now.getTime() - seconds * 1000).toISOString();

function postPayload(overrides: Record<string, unknown> = {}): Record<string, unknown> {
	return {
		id: 'post-1',
		author_type: 'user',
		post_type: 'status',
		content: 'Primeira publicação',
		project_id: null,
		project: null,
		event_type: null,
		event_id: null,
		image_url: null,
		is_edited: false,
		author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
		likes_count: 3,
		comments_count: 2,
		liked: true,
		saved: false,
		created_at: '2026-12-06T11:00:00Z',
		updated_at: '2026-12-06T11:00:00Z',
		...overrides
	};
}

describe('parseFeedPage', () => {
	test('mapeia itens, cursor e flag de próxima página', () => {
		const page = parseFeedPage({
			items: [postPayload()],
			next_cursor: 'abc',
			has_more: true
		});

		expect(page).not.toBeNull();
		expect(page?.next_cursor).toBe('abc');
		expect(page?.has_more).toBe(true);
		expect(page?.items).toHaveLength(1);
		expect(page?.items[0]).toMatchObject({
			id: 'post-1',
			post_type: 'status',
			content: 'Primeira publicação',
			likes_count: 3,
			comments_count: 2,
			liked: true,
			saved: false,
			author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' }
		});
	});

	test('descarta itens malformados sem derrubar a página', () => {
		const page = parseFeedPage({
			items: [
				postPayload(),
				{ ...postPayload({ id: 'sem-autor' }), author: null },
				{ ...postPayload({ id: 'tipo-invalido' }), post_type: 'memes' },
				{ ...postPayload({ id: 'sem-data' }), created_at: null }
			],
			next_cursor: null,
			has_more: false
		});

		expect(page?.items.map((item) => item.id)).toEqual(['post-1']);
	});

	test('normaliza campos ausentes', () => {
		const page = parseFeedPage({ items: [postPayload({ likes_count: null, is_edited: 'sim' })] });

		expect(page?.items[0].likes_count).toBe(0);
		expect(page?.items[0].is_edited).toBe(false);
		expect(page?.next_cursor).toBeNull();
		expect(page?.has_more).toBe(false);
	});

	test('rejeita payload inválido', () => {
		expect(parseFeedPage(null)).toBeNull();
		expect(parseFeedPage({})).toBeNull();
		expect(parseFeedPage({ items: 'nada' })).toBeNull();
	});
});

describe('parsePost', () => {
	test('exige id, conteúdo, data, autor e tipo válidos', () => {
		expect(parsePost(postPayload())).not.toBeNull();
		expect(parsePost(null)).toBeNull();
		expect(parsePost({ ...postPayload(), id: 1 })).toBeNull();
		expect(parsePost({ ...postPayload(), content: null })).toBeNull();
		expect(parsePost({ ...postPayload(), created_at: undefined })).toBeNull();
		expect(parsePost({ ...postPayload(), author: { id: 1 } })).toBeNull();
		expect(parsePost({ ...postPayload(), post_type: 'memes' })).toBeNull();
	});
});

describe('parsePostType', () => {
	test('aceita os cinco tipos do backend', () => {
		for (const type of ['status', 'task', 'badge', 'project', 'validation'] as const) {
			expect(parsePostType(type)).toBe(type);
		}
	});

	test('rejeita valores desconhecidos', () => {
		expect(parsePostType('memes')).toBeNull();
		expect(parsePostType(null)).toBeNull();
		expect(parsePostType(42)).toBeNull();
	});
});

describe('postTypeLabel', () => {
	test('rotula cada tipo em pt-BR', () => {
		expect(postTypeLabel('status')).toBe('Publicação');
		expect(postTypeLabel('task')).toBe('Tarefa concluída');
		expect(postTypeLabel('badge')).toBe('Badge conquistada');
		expect(postTypeLabel('project')).toBe('Atualização de projeto');
		expect(postTypeLabel('validation')).toBe('Validação de horas');
	});
});

describe('authorInitial', () => {
	test('usa a primeira letra do nome', () => {
		expect(authorInitial({ id: '1', nome: 'ana', email: 'ana@example.com' })).toBe('A');
	});

	test('cai para o e-mail quando não há nome', () => {
		expect(authorInitial({ id: '1', nome: '   ', email: 'bruno@example.com' })).toBe('B');
	});

	test('usa interrogação quando não há nome nem e-mail', () => {
		expect(authorInitial({ id: '1', nome: '', email: '' })).toBe('?');
	});
});

describe('formatPostDate', () => {
	test('mostra "agora" para menos de um minuto', () => {
		expect(formatPostDate(ago(30), now)).toBe('agora');
	});

	test('mostra minutos', () => {
		expect(formatPostDate(ago(5 * 60), now)).toBe('há 5 min');
	});

	test('mostra horas', () => {
		expect(formatPostDate(ago(3 * 60 * 60), now)).toBe('há 3 h');
	});

	test('mostra dias com singular e plural', () => {
		expect(formatPostDate(ago(24 * 60 * 60), now)).toBe('há 1 dia');
		expect(formatPostDate(ago(3 * 24 * 60 * 60), now)).toBe('há 3 dias');
	});

	test('mostra data para publicações antigas', () => {
		expect(formatPostDate(ago(30 * 24 * 60 * 60), now)).toMatch(/\d{2}\/\d{2}\/\d{4}/);
	});

	test('não quebra com data inválida', () => {
		expect(formatPostDate('não é data', now)).toBe('');
	});

	test('trata data futura como agora', () => {
		expect(formatPostDate(new Date(now.getTime() + 60_000).toISOString(), now)).toBe('agora');
	});
});

describe('postContentError', () => {
	test('exige texto não vazio', () => {
		expect(postContentError('')).toBe('Escreva algo para publicar.');
		expect(postContentError('   \n\t ')).toBe('Escreva algo para publicar.');
	});

	test('aceita texto normal e no limite', () => {
		expect(postContentError('Olá, comunidade!')).toBeNull();
		expect(postContentError('a'.repeat(MAX_POST_CONTENT))).toBeNull();
	});

	test('rejeita texto acima do limite', () => {
		expect(postContentError('a'.repeat(MAX_POST_CONTENT + 1))).toBe(
			`O texto pode ter no máximo ${MAX_POST_CONTENT} caracteres.`
		);
	});
});

function commentPayload(overrides: Record<string, unknown> = {}): Record<string, unknown> {
	return {
		id: 'comment-1',
		post_id: 'post-1',
		parent_id: null,
		content: 'Comentário',
		author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
		likes_count: 2,
		liked: true,
		replies: [],
		created_at: '2026-12-06T11:00:00Z',
		updated_at: '2026-12-06T11:00:00Z',
		...overrides
	};
}

describe('parseComment', () => {
	test('mapeia comentário e respostas', () => {
		const comment = parseComment(
			commentPayload({
				replies: [
					commentPayload({ id: 'reply-1', parent_id: 'comment-1', content: 'Resposta' })
				]
			})
		);

		expect(comment).not.toBeNull();
		expect(comment?.post_id).toBe('post-1');
		expect(comment?.likes_count).toBe(2);
		expect(comment?.liked).toBe(true);
		expect(comment?.replies).toHaveLength(1);
		expect(comment?.replies[0]).toMatchObject({
			id: 'reply-1',
			parent_id: 'comment-1',
			content: 'Resposta'
		});
	});

	test('descarta respostas malformadas', () => {
		const comment = parseComment(
			commentPayload({ replies: [commentPayload(), { id: 'quebrado' }] })
		);

		expect(comment?.replies).toHaveLength(1);
	});

	test('normaliza campos ausentes', () => {
		const comment = parseComment(
			commentPayload({ likes_count: null, replies: null, liked: 'sim' })
		);

		expect(comment?.likes_count).toBe(0);
		expect(comment?.liked).toBe(false);
		expect(comment?.replies).toEqual([]);
	});

	test('rejeita payload inválido', () => {
		expect(parseComment(null)).toBeNull();
		expect(parseComment({ ...commentPayload(), id: 1 })).toBeNull();
		expect(parseComment({ ...commentPayload(), content: null })).toBeNull();
		expect(parseComment({ ...commentPayload(), created_at: undefined })).toBeNull();
		expect(parseComment({ ...commentPayload(), author: null })).toBeNull();
	});
});

describe('parseCommentPage', () => {
	test('mapeia itens, cursor e flag', () => {
		const page = parseCommentPage({
			items: [commentPayload()],
			next_cursor: 'abc',
			has_more: true
		});

		expect(page?.items).toHaveLength(1);
		expect(page?.next_cursor).toBe('abc');
		expect(page?.has_more).toBe(true);
	});

	test('descarta itens inválidos e normaliza ausentes', () => {
		const page = parseCommentPage({ items: [commentPayload(), { id: 'x' }] });

		expect(page?.items.map((item) => item.id)).toEqual(['comment-1']);
		expect(page?.next_cursor).toBeNull();
		expect(page?.has_more).toBe(false);
	});

	test('rejeita payload inválido', () => {
		expect(parseCommentPage(null)).toBeNull();
		expect(parseCommentPage({})).toBeNull();
		expect(parseCommentPage({ items: 'nada' })).toBeNull();
	});
});

describe('commentContentError', () => {
	test('exige texto não vazio', () => {
		expect(commentContentError('')).toBe('Escreva um comentário.');
		expect(commentContentError('   ')).toBe('Escreva um comentário.');
	});

	test('aceita texto normal e no limite', () => {
		expect(commentContentError('Boa!')).toBeNull();
		expect(commentContentError('a'.repeat(MAX_COMMENT_CONTENT))).toBeNull();
	});

	test('rejeita acima do limite', () => {
		expect(commentContentError('a'.repeat(MAX_COMMENT_CONTENT + 1))).toBe(
			`O comentário pode ter no máximo ${MAX_COMMENT_CONTENT} caracteres.`
		);
	});
});
