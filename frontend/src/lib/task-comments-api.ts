import { asRecord } from './json.ts';
import { parseTaskComment, parseTaskCommentList, type TaskComment } from './task-comments.ts';

/** Lê os comentários da tarefa no BFF; qualquer falha vira null para a tela tentar de novo. */
export async function fetchTaskComments(taskId: string): Promise<TaskComment[] | null> {
	try {
		const response = await fetch(`/api/boards/tasks/${taskId}/comments`, {
			headers: { accept: 'application/json' }
		});
		if (!response.ok) return null;
		return parseTaskCommentList(await response.json());
	} catch {
		return null;
	}
}

export type TaskCommentResult =
	| { ok: true; comment: TaskComment }
	| { ok: false; error: string };

export type TaskCommentDeleteResult = { ok: true } | { ok: false; error: string };

function validationMessage(payload: unknown): string | null {
	const body = asRecord(payload);
	if (!body) return null;
	if (typeof body.error === 'string') return body.error;
	if (typeof body.detail === 'string') return body.detail;
	if (!Array.isArray(body.detail)) return null;

	const messages = body.detail.flatMap((item) => {
		const entry = asRecord(item);
		if (!entry || typeof entry.msg !== 'string') return [];
		return [entry.msg.replace(/^Value error, /, '')];
	});
	return messages.length ? messages.join(' ') : null;
}

const FORBIDDEN_MESSAGE = 'Você não tem permissão para comentar nesta tarefa.';
const FORBIDDEN_EDIT_MESSAGE = 'Você só pode editar os seus comentários.';
const FORBIDDEN_DELETE_MESSAGE = 'Você só pode apagar os seus comentários.';
const MISSING_MESSAGE = 'Este comentário não existe mais.';

async function failure(response: Response, forbidden: string): Promise<string> {
	if (response.status === 401) {
		return 'Sua sessão expirou. Entre novamente para continuar.';
	}
	if (response.status === 403) return forbidden;
	if (response.status === 404) return MISSING_MESSAGE;
	if (response.status >= 500) {
		return 'Não foi possível concluir a ação agora. Tente novamente em instantes.';
	}

	const payload: unknown = await response.json().catch(() => null);
	return validationMessage(payload) ?? 'Não foi possível concluir a ação. Tente novamente.';
}

async function sendComment(
	taskId: string,
	method: 'POST' | 'PATCH',
	path: string,
	content: string,
	forbidden: string,
	parentId?: string
): Promise<TaskCommentResult> {
	try {
		const body: Record<string, string> = { content };
		if (parentId) body.parent_id = parentId;
		const response = await fetch(path, {
			method,
			headers: { accept: 'application/json', 'content-type': 'application/json' },
			body: JSON.stringify(body)
		});
		if (!response.ok) {
			return { ok: false, error: await failure(response, forbidden) };
		}

		const comment = parseTaskComment(await response.json().catch(() => null));
		if (!comment || comment.task_id !== taskId) {
			return {
				ok: false,
				error: 'O servidor respondeu sem os dados do comentário. Tente novamente.'
			};
		}
		return { ok: true, comment };
	} catch {
		return {
			ok: false,
			error: 'Não foi possível conectar ao serviço de comentários. Tente novamente.'
		};
	}
}

/** Escreve um Comentário de tarefa, ou uma Resposta quando `parentId` vem preenchido. */
export function createTaskComment(
	taskId: string,
	content: string,
	parentId?: string
): Promise<TaskCommentResult> {
	return sendComment(
		taskId,
		'POST',
		`/api/boards/tasks/${taskId}/comments`,
		content,
		FORBIDDEN_MESSAGE,
		parentId
	);
}

/** Edita o próprio comentário; o servidor devolve o markdown já renderizado. */
export function updateTaskComment(
	taskId: string,
	commentId: string,
	content: string
): Promise<TaskCommentResult> {
	return sendComment(
		taskId,
		'PATCH',
		`/api/boards/tasks/${taskId}/comments/${commentId}`,
		content,
		FORBIDDEN_EDIT_MESSAGE
	);
}

/** Apaga um comentário próprio, ou qualquer um quando a sessão é de `admin/owner`. */
export async function deleteTaskComment(
	taskId: string,
	commentId: string
): Promise<TaskCommentDeleteResult> {
	try {
		const response = await fetch(`/api/boards/tasks/${taskId}/comments/${commentId}`, {
			method: 'DELETE',
			headers: { accept: 'application/json' }
		});
		if (!response.ok) {
			return { ok: false, error: await failure(response, FORBIDDEN_DELETE_MESSAGE) };
		}
		return { ok: true };
	} catch {
		return {
			ok: false,
			error: 'Não foi possível conectar ao serviço de comentários. Tente novamente.'
		};
	}
}
