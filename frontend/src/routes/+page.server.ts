import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { parseBoard, parsePriority, resolveDeepLinkTask } from '#lib/boards.ts';
import { parseBoardHours, parseHourTotals, type BoardHours, type HourTotal } from '#lib/hours.ts';
import { backendFetch } from '#lib/server/backend.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function boardUrl(formData: FormData): string {
	const boardId = String(formData.get('board_id') ?? '');
	return UUID_PATTERN.test(boardId) ? `/?board=${boardId}` : '/';
}


function requireToken(token: string | undefined): string {
	if (!token) redirect(303, '/login');
	return token;
}

export const load: PageServerLoad = async ({ locals, url }) => {
	const token = requireToken(locals.token);
	const userId = locals.user?.id ?? null;

	try {
		const [boardsResponse, hoursResponse] = await Promise.all([
			backendFetch('/api/v1/boards', token),
			backendFetch('/api/v1/companion/hours', token).catch(() => null)
		]);

		if (!boardsResponse.ok) {
			return {
				board: null,
				taskId: null as string | null,
				hourTotals: [] as HourTotal[],
				boardHours: null as BoardHours | null,
				unavailable: true,
				userId
			};
		}

		const payload: unknown = await boardsResponse.json().catch(() => []);
		const boards = Array.isArray(payload)
			? payload.flatMap((item) => {
					const board = parseBoard(item);
					return board ? [board] : [];
				})
			: [];

		let hourTotals: HourTotal[] = [];
		if (hoursResponse?.ok) {
			hourTotals = parseHourTotals(await hoursResponse.json().catch(() => null));
		}

		function prioridade(item: (typeof boards)[number]): number {
			if (item.owner_id === userId) return 0;
			const papel = item.members.find((member) => member.user_id === userId)?.role;
			return papel === 'admin' ? 1 : papel === 'member' ? 2 : 3;
		}

		const requested = url.searchParams.get('board');
		const ordenados = [...boards].sort(
			(a, b) => prioridade(a) - prioridade(b) || a.title.localeCompare(b.title, 'pt-BR')
		);
		const board = boards.find((item) => item.id === requested) ?? ordenados[0] ?? null;
		let boardHours: BoardHours | null = null;
		if (board && userId) {
			const isAdmin =
				board.owner_id === userId ||
				board.members.some(
					(member) => member.user_id === userId && (member.role === 'admin' || member.role === 'owner')
				);
			if (isAdmin) {
				const response = await backendFetch(
					`/api/v1/companion/boards/${board.id}/hours`,
					token
				).catch(() => null);
				if (response?.ok) {
					boardHours = parseBoardHours(await response.json().catch(() => null));
				}
			}
		}

		const taskId = resolveDeepLinkTask(board, url.searchParams.get('task'));

		return { board, taskId, hourTotals, boardHours, unavailable: false, userId };
	} catch {
		return {
			board: null,
			taskId: null as string | null,
			hourTotals: [] as HourTotal[],
			boardHours: null as BoardHours | null,
			unavailable: true,
			userId
		};
	}
};

async function backendError(response: Response): Promise<string> {
	if (response.status === 401 || response.status === 403) {
		return 'Sua sessão expirou. Entre novamente para continuar.';
	}
	if (response.status === 404) {
		return 'A tarefa selecionada não existe mais.';
	}
	if (response.status >= 500) {
		return 'Não foi possível salvar a tarefa agora. Tente novamente em instantes.';
	}

	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string') return body.error;
		if (typeof body.detail === 'string') return body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}

	return 'Não foi possível salvar a tarefa. Confira os dados e tente novamente.';
}

export const actions: Actions = {
	create: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const formData = await request.formData();
		const title = String(formData.get('title') ?? '').trim();
		const description = String(formData.get('description') ?? '').trim();
		const columnId = String(formData.get('column_id') ?? '');
		const rawAssignee = String(formData.get('assignee_id') ?? '');
		const rawPriority = String(formData.get('priority') ?? 'medium');
		const priority = parsePriority(rawPriority);
		const values = { title, description, column_id: columnId, priority, assignee_id: rawAssignee };

		if (!title) {
			return fail(400, { error: 'Informe um título para a tarefa.', values });
		}
		if (title.length > 255) {
			return fail(400, { error: 'O título pode ter no máximo 255 caracteres.', values });
		}
		if (!UUID_PATTERN.test(columnId)) {
			return fail(400, { error: 'Selecione uma coluna válida.', values });
		}
		if (rawAssignee && !UUID_PATTERN.test(rawAssignee)) {
			return fail(400, { error: 'Selecione um responsável válido.', values });
		}

		try {
			const response = await backendFetch('/api/v1/boards/tasks', token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({
					column_id: columnId,
					title,
					description: description || null,
					priority,
					assignee_id: rawAssignee || null
				})
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendError(response), values });
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível conectar ao serviço de tarefas. Tente novamente.',
				values
			});
		}

		return redirect(303, boardUrl(formData));
	},

	move: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');
		const columnId = String(formData.get('column_id') ?? '');

		if (!UUID_PATTERN.test(taskId) || !UUID_PATTERN.test(columnId)) {
			return fail(400, { error: 'Movimentação inválida.' });
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ column_id: columnId })
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendError(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível mover a tarefa. Tente novamente.' });
		}

		return redirect(303, boardUrl(formData));
	},

	assign: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');
		const rawAssignee = String(formData.get('assignee_id') ?? '');

		if (!UUID_PATTERN.test(taskId)) {
			return fail(400, { error: 'Tarefa inválida.' });
		}
		if (rawAssignee && !UUID_PATTERN.test(rawAssignee)) {
			return fail(400, { error: 'Responsável inválido.' });
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ assignee_id: rawAssignee || null })
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendError(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível definir o responsável. Tente novamente.' });
		}

		return redirect(303, boardUrl(formData));
	},

	delete: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');

		if (!UUID_PATTERN.test(taskId)) {
			return fail(400, { error: 'Tarefa inválida.' });
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, token, {
				method: 'DELETE'
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendError(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível excluir a tarefa. Tente novamente.' });
		}

		return redirect(303, boardUrl(formData));
	},


};
