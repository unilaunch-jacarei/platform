import { asRecord } from './json.ts';
import { parseImagemDePerfil, type ImagemDePerfil } from './perfil.ts';

export type TaskCommentAuthor = {
	id: string;
	nome: string;
	email: string;
	imagem: ImagemDePerfil | null;
};

/** Comentário de topo respondido, com a identidade de quem escreveu. */
export type TaskCommentParent = {
	id: string;
	author: TaskCommentAuthor | null;
};

/** **Comentário de tarefa** como o servidor devolve: markdown cru e HTML sanitizado. */
export type TaskComment = {
	id: string;
	task_id: string;
	parent_id: string | null;
	parent: TaskCommentParent | null;
	content: string;
	content_html: string | null;
	source: string | null;
	author: TaskCommentAuthor;
	mentions: TaskCommentAuthor[];
	is_own: boolean;
	is_edited: boolean;
	edited_at: string | null;
	created_at: string;
	updated_at: string;
};

/** Conversa plana com um nível: o comentário de topo e as respostas dele. */
export type TaskCommentThread = {
	comment: TaskComment;
	replies: TaskComment[];
};

export const MAX_TASK_COMMENT = 5000;

function asText(value: unknown): string | null {
	return typeof value === 'string' && value.trim() ? value : null;
}

function asDate(value: unknown): string | null {
	if (typeof value !== 'string' || !value) return null;
	return Number.isNaN(new Date(value).getTime()) ? null : value;
}

function parseAuthor(value: unknown): TaskCommentAuthor | null {
	const author = asRecord(value);
	if (!author || typeof author.id !== 'string') return null;
	return {
		id: author.id,
		nome: typeof author.nome === 'string' ? author.nome : '',
		email: typeof author.email === 'string' ? author.email : '',
		imagem: parseImagemDePerfil(author.imagem)
	};
}

function parseParent(value: unknown): TaskCommentParent | null {
	const parent = asRecord(value);
	if (!parent || typeof parent.id !== 'string') return null;
	return { id: parent.id, author: parseAuthor(parent.author) };
}

function parseMentions(value: unknown): TaskCommentAuthor[] {
	if (!Array.isArray(value)) return [];
	return value.flatMap((item) => {
		const mention = parseAuthor(item);
		return mention ? [mention] : [];
	});
}

/** Lê um Comentário de tarefa; payload inválido vira null para a lista descartar. */
export function parseTaskComment(value: unknown): TaskComment | null {
	const comment = asRecord(value);
	if (
		!comment ||
		typeof comment.id !== 'string' ||
		typeof comment.task_id !== 'string' ||
		typeof comment.content !== 'string' ||
		typeof comment.created_at !== 'string'
	) {
		return null;
	}

	const author = parseAuthor(comment.author);
	if (!author) return null;

	const editedAt = asDate(comment.edited_at);
	return {
		id: comment.id,
		task_id: comment.task_id,
		parent_id: typeof comment.parent_id === 'string' ? comment.parent_id : null,
		parent: parseParent(comment.parent),
		content: comment.content,
		content_html: asText(comment.content_html),
		source: asText(comment.source),
		author,
		mentions: parseMentions(comment.mentions),
		is_own: comment.is_own === true,
		is_edited: comment.is_edited === true || editedAt !== null,
		edited_at: editedAt,
		created_at: comment.created_at,
		updated_at: typeof comment.updated_at === 'string' ? comment.updated_at : comment.created_at
	};
}

export function parseTaskCommentList(value: unknown): TaskComment[] {
	if (!Array.isArray(value)) return [];
	return value.flatMap((item) => {
		const comment = parseTaskComment(item);
		return comment ? [comment] : [];
	});
}

/** Valida o texto antes do envio e devolve a mensagem de erro (ou null). */
export function taskCommentError(value: string): string | null {
	const content = value.trim();
	if (!content) return 'Escreva um comentário.';
	if (content.length > MAX_TASK_COMMENT) {
		return 'O comentário pode ter no máximo 5.000 caracteres.';
	}
	return null;
}

export function replaceTaskComment(comments: TaskComment[], updated: TaskComment): TaskComment[] {
	if (!comments.some((comment) => comment.id === updated.id)) return comments;
	return comments.map((comment) => (comment.id === updated.id ? updated : comment));
}

/** Remove o comentário e as respostas dele, como o servidor faz em cascata. */
export function removeTaskComment(comments: TaskComment[], id: string): TaskComment[] {
	return comments.filter((comment) => comment.id !== id && comment.parent_id !== id);
}

function byCreatedAt(left: TaskComment, right: TaskComment): number {
	return new Date(left.created_at).getTime() - new Date(right.created_at).getTime();
}

/**
 * Agrupa as respostas embaixo do Comentário de topo. Resposta órfã — de um topo
 * já apagado — continua visível como comentário de topo para não sumir da conversa.
 */
export function groupTaskComments(comments: TaskComment[]): TaskCommentThread[] {
	const ids = new Set(comments.map((comment) => comment.id));
	const repliesById = new Map<string, TaskComment[]>();
	const threads: TaskCommentThread[] = [];

	for (const comment of comments) {
		if (comment.parent_id && ids.has(comment.parent_id)) {
			const replies = repliesById.get(comment.parent_id) ?? [];
			replies.push(comment);
			repliesById.set(comment.parent_id, replies);
			continue;
		}
		threads.push({ comment, replies: [] });
	}

	for (const thread of threads) {
		thread.replies = (repliesById.get(thread.comment.id) ?? []).sort(byCreatedAt);
	}
	return threads;
}
