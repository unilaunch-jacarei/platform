import { asCount, asRecord } from './json.ts';
import { parseImagemDePerfil, type ImagemDePerfil } from './perfil.ts';

export type PostType = 'status' | 'task' | 'badge' | 'project' | 'validation';
export type AuthorType = 'user' | 'system';

export type FeedAuthor = {
	id: string;
	nome: string;
	email: string;
	imagem: ImagemDePerfil | null;
};

/** Identidade exibida ao lado do conteúdo; o Nome é nulo para membro sem nome. */
export type AuthorIdentity = {
	id: string;
	nome: string | null;
	email: string;
};

export type FeedProject = {
	id: string;
	title: string;
};

export type FeedPost = {
	id: string;
	author_type: AuthorType;
	post_type: PostType;
	content: string;
	project_id: string | null;
	project: FeedProject | null;
	event_type: string | null;
	event_id: string | null;
	image_url: string | null;
	is_edited: boolean;
	author: FeedAuthor;
	likes_count: number;
	comments_count: number;
	liked: boolean;
	saved: boolean;
	is_own: boolean;
	created_at: string;
	updated_at: string;
};

export type FeedPage = {
	items: FeedPost[];
	next_cursor: string | null;
	has_more: boolean;
};

export const POST_TYPE_FILTERS: readonly { value: PostType; label: string }[] = [
	{ value: 'status', label: 'Publicações' },
	{ value: 'task', label: 'Tarefas' },
	{ value: 'badge', label: 'Badges' },
	{ value: 'project', label: 'Projetos' },
	{ value: 'validation', label: 'Validações' }
];

const POST_TYPES: readonly PostType[] = ['status', 'task', 'badge', 'project', 'validation'];
const AUTHOR_TYPES: readonly AuthorType[] = ['user', 'system'];

const POST_TYPE_LABELS: Record<PostType, string> = {
	status: 'Publicação',
	task: 'Tarefa concluída',
	badge: 'Badge conquistada',
	project: 'Atualização de projeto',
	validation: 'Validação de horas'
};

function parseAuthor(value: unknown): FeedAuthor | null {
	const author = asRecord(value);
	if (!author || typeof author.id !== 'string') return null;
	return {
		id: author.id,
		nome: typeof author.nome === 'string' ? author.nome : '',
		email: typeof author.email === 'string' ? author.email : '',
		imagem: parseImagemDePerfil(author.imagem)
	};
}

function parseProject(value: unknown): FeedProject | null {
	const project = asRecord(value);
	if (!project || typeof project.id !== 'string' || typeof project.title !== 'string') {
		return null;
	}
	return { id: project.id, title: project.title };
}

export function parsePostType(value: unknown): PostType | null {
	return POST_TYPES.includes(value as PostType) ? (value as PostType) : null;
}

export function parsePost(value: unknown): FeedPost | null {
	const post = asRecord(value);
	if (
		!post ||
		typeof post.id !== 'string' ||
		typeof post.content !== 'string' ||
		typeof post.created_at !== 'string'
	) {
		return null;
	}

	const author = parseAuthor(post.author);
	const postType = parsePostType(post.post_type);
	if (!author || !postType) return null;

	return {
		id: post.id,
		author_type: AUTHOR_TYPES.includes(post.author_type as AuthorType)
			? (post.author_type as AuthorType)
			: 'user',
		post_type: postType,
		content: post.content,
		project_id: typeof post.project_id === 'string' ? post.project_id : null,
		project: parseProject(post.project),
		event_type: typeof post.event_type === 'string' ? post.event_type : null,
		event_id: typeof post.event_id === 'string' ? post.event_id : null,
		image_url: typeof post.image_url === 'string' ? post.image_url : null,
		is_edited: post.is_edited === true,
		author,
		likes_count: asCount(post.likes_count),
		comments_count: asCount(post.comments_count),
		liked: post.liked === true,
		saved: post.saved === true,
		is_own: post.is_own === true,
		created_at: post.created_at,
		updated_at: typeof post.updated_at === 'string' ? post.updated_at : post.created_at
	};
}

export function parseFeedPage(value: unknown): FeedPage | null {
	const page = asRecord(value);
	if (!page || !Array.isArray(page.items)) return null;

	return {
		items: page.items.flatMap((item) => {
			const post = parsePost(item);
			return post ? [post] : [];
		}),
		next_cursor: typeof page.next_cursor === 'string' ? page.next_cursor : null,
		has_more: page.has_more === true
	};
}

export function postTypeLabel(type: PostType): string {
	return POST_TYPE_LABELS[type];
}

export function authorDisplayName(author: AuthorIdentity): string {
	return (author.nome ?? '').trim() || author.email.trim() || 'Pessoa da comunidade';
}

export function authorInitial(author: AuthorIdentity): string {
	const source = (author.nome ?? '').trim() || author.email.trim();
	return source ? source.charAt(0).toLocaleUpperCase('pt-BR') : '?';
}

export function formatPostDate(value: string, now: Date = new Date()): string {
	const date = new Date(value);
	if (Number.isNaN(date.getTime())) return '';

	const elapsedSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);
	if (elapsedSeconds < 60) return 'agora';

	const minutes = Math.floor(elapsedSeconds / 60);
	if (minutes < 60) return `há ${minutes} min`;

	const hours = Math.floor(minutes / 60);
	if (hours < 24) return `há ${hours} h`;

	const days = Math.floor(hours / 24);
	if (days < 7) return `há ${days} ${days === 1 ? 'dia' : 'dias'}`;

	return date.toLocaleDateString('pt-BR', {
		day: '2-digit',
		month: '2-digit',
		year: 'numeric'
	});
}

export const MAX_POST_CONTENT = 5000;

/** Valida o texto antes do envio e devolve a mensagem de erro (ou null). */
export function postContentError(value: string): string | null {
	const content = value.trim();
	if (!content) return 'Escreva algo para publicar.';
	if (content.length > MAX_POST_CONTENT) {
		return `O texto pode ter no máximo ${MAX_POST_CONTENT} caracteres.`;
	}
	return null;
}

export type CommentItem = {
	id: string;
	post_id: string;
	parent_id: string | null;
	content: string;
	author: FeedAuthor;
	likes_count: number;
	liked: boolean;
	is_own: boolean;
	replies: CommentItem[];
	created_at: string;
	updated_at: string;
};

export type CommentPage = {
	items: CommentItem[];
	next_cursor: string | null;
	has_more: boolean;
};

export const MAX_COMMENT_CONTENT = 2000;

/** Valida o texto do comentário/resposta antes do envio. */
export function commentContentError(value: string): string | null {
	const content = value.trim();
	if (!content) return 'Escreva um comentário.';
	if (content.length > MAX_COMMENT_CONTENT) {
		return `O comentário pode ter no máximo ${MAX_COMMENT_CONTENT} caracteres.`;
	}
	return null;
}

export function parseComment(value: unknown): CommentItem | null {
	const comment = asRecord(value);
	if (
		!comment ||
		typeof comment.id !== 'string' ||
		typeof comment.content !== 'string' ||
		typeof comment.created_at !== 'string'
	) {
		return null;
	}

	const author = parseAuthor(comment.author);
	if (!author) return null;

	return {
		id: comment.id,
		post_id: typeof comment.post_id === 'string' ? comment.post_id : '',
		parent_id: typeof comment.parent_id === 'string' ? comment.parent_id : null,
		content: comment.content,
		author,
		likes_count: asCount(comment.likes_count),
		liked: comment.liked === true,
		is_own: comment.is_own === true,
		replies: Array.isArray(comment.replies)
			? comment.replies.flatMap((reply) => {
					const parsed = parseComment(reply);
					return parsed ? [parsed] : [];
				})
			: [],
		created_at: comment.created_at,
		updated_at: typeof comment.updated_at === 'string' ? comment.updated_at : comment.created_at
	};
}

export function parseCommentPage(value: unknown): CommentPage | null {
	const page = asRecord(value);
	if (!page || !Array.isArray(page.items)) return null;

	return {
		items: page.items.flatMap((item) => {
			const comment = parseComment(item);
			return comment ? [comment] : [];
		}),
		next_cursor: typeof page.next_cursor === 'string' ? page.next_cursor : null,
		has_more: page.has_more === true
	};
}

export type OptimisticCommentInput = {
	id: string;
	postId: string;
	parentId: string | null;
	content: string;
	author: AuthorIdentity;
	createdAt: string;
};

/** Evita que o item temporário pisque com identidade provisória antes da resposta do servidor. */
export function createOptimisticComment(input: OptimisticCommentInput): CommentItem {
	return {
		id: input.id,
		post_id: input.postId,
		parent_id: input.parentId,
		content: input.content,
		author: {
			id: input.author.id,
			nome: input.author.nome ?? '',
			email: input.author.email,
			imagem: null
		},
		likes_count: 0,
		liked: false,
		is_own: true,
		replies: [],
		created_at: input.createdAt,
		updated_at: input.createdAt
	};
}

export function toggleLikeState(post: FeedPost): FeedPost {
	return {
		...post,
		liked: !post.liked,
		likes_count: Math.max(0, post.likes_count + (post.liked ? -1 : 1))
	};
}

export function toggleSaveState(post: FeedPost): FeedPost {
	return { ...post, saved: !post.saved };
}

/** Aplica o engajamento autoritativo sem descartar contadores locais (ex.: comentários). */
export function mergeEngagement(current: FeedPost, updated: FeedPost): FeedPost {
	return {
		...current,
		liked: updated.liked,
		likes_count: updated.likes_count,
		saved: updated.saved
	};
}

export function revertLikeState(current: FeedPost, previous: FeedPost): FeedPost {
	return { ...current, liked: previous.liked, likes_count: previous.likes_count };
}

export function revertSaveState(current: FeedPost, previous: FeedPost): FeedPost {
	return { ...current, saved: previous.saved };
}
