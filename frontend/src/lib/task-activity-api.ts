import { parseTaskActivityPage, type TaskActivityPage } from './task-activity.ts';

export type TaskActivityResult = { ok: true; page: TaskActivityPage } | { ok: false; error: string };

function failureMessage(response: Response): string {
	if (response.status === 401) {
		return 'Sua sessão expirou. Entre novamente para continuar.';
	}
	if (response.status === 403 || response.status === 404) {
		return 'Você não tem mais acesso a esta tarefa.';
	}
	return 'Não foi possível carregar a atividade agora. Tente novamente em instantes.';
}

/** Lê a **Atividade da tarefa** no BFF; cada falha vira uma mensagem para a timeline. */
export async function fetchTaskActivity(
	taskId: string,
	cursor?: string | null
): Promise<TaskActivityResult> {
	const query = cursor ? `?cursor=${encodeURIComponent(cursor)}` : '';
	try {
		const response = await fetch(`/api/boards/tasks/${taskId}/activity${query}`, {
			headers: { accept: 'application/json' }
		});
		if (!response.ok) {
			return { ok: false, error: failureMessage(response) };
		}
		return { ok: true, page: parseTaskActivityPage(await response.json()) };
	} catch {
		return {
			ok: false,
			error: 'Não foi possível conectar ao serviço de tarefas. Tente novamente.'
		};
	}
}
