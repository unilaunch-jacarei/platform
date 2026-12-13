import { parseTaskDetail, type TaskDetail } from '#lib/task-detail.ts';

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
