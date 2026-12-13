import { asRecord } from '#lib/json.ts';
import {
	parseTaskDetail,
	parseTaskMutation,
	type TaskDetail,
	type TaskMutation
} from '#lib/task-detail.ts';
import type { TaskPatch } from '#lib/task-edit.ts';

/** Lê o detalhe da tarefa no BFF; qualquer falha vira null para a tela tentar de novo. */
export async function fetchTaskDetail(taskId: string): Promise<TaskDetail | null> {
	try {
		const response = await fetch(`/api/boards/tasks/${taskId}`, {
			headers: { accept: 'application/json' }
		});
		if (!response.ok) return null;
		return parseTaskDetail(await response.json());
	} catch {
		return null;
	}
}

export type TaskSaveResult =
	| { ok: true; task: TaskMutation }
	| { ok: false; error: string };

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

async function saveErrorMessage(response: Response): Promise<string> {
	if (response.status === 401) {
		return 'Sua sessão expirou. Entre novamente para continuar.';
	}
	if (response.status === 403) {
		return 'Você não tem permissão para editar esta tarefa.';
	}
	if (response.status === 404) {
		return 'Esta tarefa não existe mais.';
	}
	if (response.status >= 500) {
		return 'Não foi possível salvar as alterações agora. Tente novamente em instantes.';
	}

	const body: unknown = await response.json().catch(() => null);
	return (
		validationMessage(body) ??
		'Não foi possível salvar as alterações. Confira os campos e tente novamente.'
	);
}

/** Salva os campos da tarefa pelo BFF, devolvendo a tarefa atualizada ou a mensagem de erro. */
export async function updateTask(taskId: string, patch: TaskPatch): Promise<TaskSaveResult> {
	try {
		const response = await fetch(`/api/boards/tasks/${taskId}`, {
			method: 'PATCH',
			headers: { accept: 'application/json', 'content-type': 'application/json' },
			body: JSON.stringify(patch)
		});
		if (!response.ok) {
			return { ok: false, error: await saveErrorMessage(response) };
		}

		const task = parseTaskMutation(await response.json());
		if (!task) {
			return {
				ok: false,
				error: 'O servidor respondeu sem os dados da tarefa. Tente novamente.'
			};
		}
		return { ok: true, task };
	} catch {
		return {
			ok: false,
			error: 'Não foi possível conectar ao serviço de tarefas. Tente novamente.'
		};
	}
}
