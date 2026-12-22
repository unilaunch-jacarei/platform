import type { ActivityFeedEntry, ActivityTab } from './atividade.ts';
import { isPapelConta, type PapelConta } from './papel-conta.ts';

/**
 * Feed social estilo Bluesky (Ticket #196): publicações curtas com vínculo
 * opcional a Projeto, curtidas, salvamentos e comentários em thread.
 *
 * Helpers puros compartilhados entre as rotas SvelteKit e os componentes.
 */

export const MAX_SOCIAL_CONTENT = 500;
export const SOCIAL_HISTORY_PAGE_SIZE = 20;
export const SOCIAL_HISTORY_DEPENDENCY = 'app:historico-publicacoes';

export type SocialFeedFilter = 'tudo' | 'seguindo' | 'publicacoes' | 'salvos';

export const SOCIAL_CATEGORIAS = ['moldura', 'capa', 'efeito', 'titulo'] as const;
export type SocialCategoria = (typeof SOCIAL_CATEGORIAS)[number];

export type SocialCosmetico = {
	id: string;
	slug: string;
	nome: string;
	raridade: string;
	tokenKey: string;
	categoria: string;
};

export type SocialAuthor = {
	id: string;
	nome: string | null;
	papelConta: PapelConta | null;
	/** Cosméticos equipados do autor (enriquecimento defensivo da Loja). */
	cosmeticosEquipados: Record<SocialCategoria, SocialCosmetico | null>;
};

export type SocialBoard = {
	id: string;
	title: string;
};

export type SocialPost = {
	id: string;
	author: SocialAuthor;
	board: SocialBoard | null;
	content: string;
	createdAt: string;
	updatedAt: string;
	likesCount: number;
	savesCount: number;
	commentsCount: number;
	liked: boolean;
	saved: boolean;
	canDelete: boolean;
};

export type SocialHistory = {
	items: SocialPost[];
	total: number;
	page: number;
};

export type SocialComment = {
	id: string;
	postId: string;
	parentId: string | null;
	author: SocialAuthor;
	content: string;
	createdAt: string;
	updatedAt: string;
	canDelete: boolean;
};

export type SocialCommentNode = {
	comment: SocialComment;
	replies: SocialCommentNode[];
};

export type SocialFeedEntry =
	| { kind: 'post'; id: string; at: string; post: SocialPost }
	| { kind: 'activity'; id: string; at: string; entry: ActivityFeedEntry };

export type SocialContentValidation =
	| { ok: true; value: string }
	| { ok: false; error: string };

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function asString(value: unknown): string | null {
	return typeof value === 'string' && value.length > 0 ? value : null;
}

function asCount(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value > 0
		? Math.floor(value)
		: 0;
}

function asBool(value: unknown): boolean {
	return value === true;
}

export function normalizeSocialContent(value: string): string {
	return value.replace(/\r\n?/g, '\n').trim();
}

/** Conta code points como o `len()` do backend (emoji conta como 1). */
export function socialCharCount(value: string): number {
	return [...normalizeSocialContent(value)].length;
}

function validateContent(
	value: string,
	emptyMessage: string,
	tooLongMessage: string
): SocialContentValidation {
	const normalized = normalizeSocialContent(value);
	if (normalized.length === 0) {
		return { ok: false, error: emptyMessage };
	}
	if ([...normalized].length > MAX_SOCIAL_CONTENT) {
		return { ok: false, error: tooLongMessage };
	}
	return { ok: true, value: normalized };
}

export function validatePostContent(value: string): SocialContentValidation {
	return validateContent(
		value,
		'Escreva algo para publicar.',
		`A publicação pode ter no máximo ${MAX_SOCIAL_CONTENT} caracteres.`
	);
}

export function validateCommentContent(value: string): SocialContentValidation {
	return validateContent(
		value,
		'Escreva um comentário.',
		`O comentário pode ter no máximo ${MAX_SOCIAL_CONTENT} caracteres.`
	);
}

function parseCosmetico(value: unknown): SocialCosmetico | null {
	const record = asRecord(value);
	if (!record) return null;
	const id = asString(record.id);
	const slug = asString(record.slug);
	const nome = asString(record.nome);
	const tokenKey = asString(record.token_key);
	const categoria = asString(record.categoria);
	if (!id || !slug || !nome || !tokenKey || !categoria) return null;
	return {
		id,
		slug,
		nome,
		raridade: asString(record.raridade) ?? 'comum',
		tokenKey,
		categoria
	};
}

function emptyCosmeticos(): Record<SocialCategoria, SocialCosmetico | null> {
	return { moldura: null, capa: null, efeito: null, titulo: null };
}

function parseCosmeticosEquipados(value: unknown): Record<SocialCategoria, SocialCosmetico | null> {
	const result = emptyCosmeticos();
	const record = asRecord(value);
	if (!record) return result;
	for (const categoria of SOCIAL_CATEGORIAS) {
		result[categoria] = parseCosmetico(record[categoria]);
	}
	return result;
}

function parseAuthor(value: unknown): SocialAuthor | null {
	const record = asRecord(value);
	if (!record) return null;
	const id = asString(record.id);
	if (!id) return null;
	return {
		id,
		nome: asString(record.nome),
		papelConta: isPapelConta(record.papel_conta) ? record.papel_conta : null,
		cosmeticosEquipados: parseCosmeticosEquipados(record.cosmeticos_equipados)
	};
}

function parseBoard(value: unknown): SocialBoard | null {
	const record = asRecord(value);
	if (!record) return null;
	const id = asString(record.id);
	const title = asString(record.title);
	if (!id || !title) return null;
	return { id, title };
}

function isValidDate(value: string): boolean {
	return !Number.isNaN(new Date(value).getTime());
}

export function parseSocialPost(value: unknown): SocialPost | null {
	const record = asRecord(value);
	if (!record) return null;
	const id = asString(record.id);
	const content = asString(record.content);
	const createdAt = asString(record.created_at);
	const author = parseAuthor(record.author);
	if (!id || !content || !createdAt || !author || !isValidDate(createdAt)) return null;
	const updatedAt = asString(record.updated_at) ?? createdAt;
	return {
		id,
		author,
		board: parseBoard(record.board),
		content,
		createdAt,
		updatedAt: isValidDate(updatedAt) ? updatedAt : createdAt,
		likesCount: asCount(record.likes_count),
		savesCount: asCount(record.saves_count),
		commentsCount: asCount(record.comments_count),
		liked: asBool(record.liked),
		saved: asBool(record.saved),
		canDelete: asBool(record.can_delete)
	};
}

function payloadItems(payload: unknown): unknown[] | null {
	if (Array.isArray(payload)) return payload;
	const record = asRecord(payload);
	if (!record || !Array.isArray(record.items)) return null;
	return record.items;
}

export function parseSocialPosts(payload: unknown): SocialPost[] | null {
	const raw = payloadItems(payload);
	if (!raw) return null;
	const posts: SocialPost[] = [];
	for (const item of raw) {
		const post = parseSocialPost(item);
		if (post) posts.push(post);
	}
	return posts.sort((left, right) => {
		const diff = new Date(right.createdAt).getTime() - new Date(left.createdAt).getTime();
		return diff !== 0 ? diff : left.id.localeCompare(right.id);
	});
}

export function parseSocialHistory(payload: unknown): SocialHistory | null {
	const record = asRecord(payload);
	if (!record || !Array.isArray(record.items)) return null;
	const { total, page } = record;
	const items = record.items.map(parseSocialPost);
	if (
		typeof total !== 'number' ||
		!Number.isSafeInteger(total) ||
		total < items.length ||
		typeof page !== 'number' ||
		!Number.isSafeInteger(page) ||
		page < 1 ||
		!items.every((item) => item !== null)
	) {
		return null;
	}
	return { items, total, page };
}

export function parseSocialComment(value: unknown): SocialComment | null {
	const record = asRecord(value);
	if (!record) return null;
	const id = asString(record.id);
	const postId = asString(record.post_id);
	const content = asString(record.content);
	const createdAt = asString(record.created_at);
	const author = parseAuthor(record.author);
	if (!id || !postId || !content || !createdAt || !author || !isValidDate(createdAt)) {
		return null;
	}
	const updatedAt = asString(record.updated_at) ?? createdAt;
	return {
		id,
		postId,
		parentId: asString(record.parent_id),
		author,
		content,
		createdAt,
		updatedAt: isValidDate(updatedAt) ? updatedAt : createdAt,
		canDelete: asBool(record.can_delete)
	};
}

export function parseSocialComments(payload: unknown): SocialComment[] | null {
	const raw = payloadItems(payload);
	if (!raw) return null;
	const comments: SocialComment[] = [];
	for (const item of raw) {
		const comment = parseSocialComment(item);
		if (comment) comments.push(comment);
	}
	return comments.sort((left, right) => {
		const diff = new Date(left.createdAt).getTime() - new Date(right.createdAt).getTime();
		return diff !== 0 ? diff : left.id.localeCompare(right.id);
	});
}

/**
 * Monta a árvore de comentários por `parentId`, preservando ordem cronológica.
 * Comentários com pai desconhecido sobem para a raiz como fallback defensivo.
 */
export function buildCommentTree(comments: SocialComment[]): SocialCommentNode[] {
	const sorted = [...comments].sort((left, right) => {
		const diff = new Date(left.createdAt).getTime() - new Date(right.createdAt).getTime();
		return diff !== 0 ? diff : left.id.localeCompare(right.id);
	});
	const nodes = new Map<string, SocialCommentNode>();
	for (const comment of sorted) {
		nodes.set(comment.id, { comment, replies: [] });
	}
	const roots: SocialCommentNode[] = [];
	for (const comment of sorted) {
		const node = nodes.get(comment.id);
		if (!node) continue;
		const parent =
			comment.parentId !== null && comment.parentId !== comment.id
				? nodes.get(comment.parentId)
				: undefined;
		if (parent) {
			parent.replies.push(node);
		} else {
			roots.push(node);
		}
	}
	return roots;
}

/** Filtro do backend social correspondente à aba da URL (null em Entregas). */
export function socialFilterForTab(tab: ActivityTab): SocialFeedFilter | null {
	if (tab === 'entregas') return null;
	return tab;
}

/** Remove um comentário e todas as respostas descendentes (cascata local). */
export function removeCommentSubtree(
	comments: SocialComment[],
	commentId: string
): SocialComment[] {
	const removed = new Set<string>([commentId]);
	let changed = true;
	while (changed) {
		changed = false;
		for (const comment of comments) {
			if (comment.parentId && removed.has(comment.parentId) && !removed.has(comment.id)) {
				removed.add(comment.id);
				changed = true;
			}
		}
	}
	return comments.filter((comment) => !removed.has(comment.id));
}

/** Mesa publicações e sinais de Atividade conforme a aba ativa. */
export function mergeSocialFeed(
	posts: SocialPost[],
	activityEntries: ActivityFeedEntry[],
	tab: ActivityTab
): SocialFeedEntry[] {
	const showPosts = tab !== 'entregas';
	const showActivity = tab === 'tudo' || tab === 'seguindo' || tab === 'entregas';
	const entries: SocialFeedEntry[] = [];

	if (showPosts) {
		for (const post of posts) {
			entries.push({
				kind: 'post',
				id: `post:${post.id}`,
				at: post.createdAt,
				post
			});
		}
	}
	if (showActivity) {
		for (const entry of activityEntries) {
			const at = entry.kind === 'burst' ? entry.latestAt : entry.item.createdAt;
			entries.push({ kind: 'activity', id: entry.id, at, entry });
		}
	}

	return entries.sort((left, right) => {
		const diff = new Date(right.at).getTime() - new Date(left.at).getTime();
		return diff !== 0 ? diff : left.id.localeCompare(right.id);
	});
}

export function postPermalink(postId: string, origin = ''): string {
	const base = origin.replace(/\/+$/, '');
	return `${base}/?aba=publicacoes&post=${encodeURIComponent(postId)}`;
}

export function legacyPostPermalink(url: URL): string | null {
	const prefix = '#post-';
	if (url.pathname !== '/' || url.searchParams.has('post') || !url.hash.startsWith(prefix)) {
		return null;
	}

	const fragment = url.hash.slice(prefix.length);
	try {
		return postPermalink(decodeURIComponent(fragment));
	} catch {
		return postPermalink(fragment);
	}
}
