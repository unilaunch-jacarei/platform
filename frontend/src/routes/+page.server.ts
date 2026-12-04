import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { parseBoard, parsePriority } from '#lib/boards.ts';
import { backendFetch } from '#lib/server/backend.ts';

type HomeTimeEntry = {
	id: string;
	board_id: string;
	board_title: string | null;
	started_at: string;
	ended_at: string | null;
	duration_seconds: number;
	status: 'open' | 'closed';
};

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function requireToken(token: string | undefined): string {
	if (!token) redirect(303, '/login');
	return token;
}

function parseTimeEntry(payload: unknown): HomeTimeEntry | null {
	const entry = asRecord(payload);
	if (
		!entry ||
		typeof entry.id !== 'string' ||
		typeof entry.board_id !== 'string' ||
		typeof entry.started_at !== 'string' ||
		typeof entry.duration_seconds !== 'number'
	) {
		return null;
	}

	return {
		id: entry.id,
		board_id: entry.board_id,
		board_title: typeof entry.board_title === 'string' ? entry.board_title : null,
		started_at: entry.started_at,
		ended_at: typeof entry.ended_at === 'string' ? entry.ended_at : null,
		duration_seconds: entry.duration_seconds,
		status: entry.status === 'closed' ? 'closed' : 'open'
	};
}

export const load: PageServerLoad = async ({ locals }) => {
	const token = requireToken(locals.token);

	try {
		const [boardsResponse, activeResponse] = await Promise.all([
			backendFetch('/api/v1/boards', token),
			backendFetch('/api/v1/ponto/ativo', token).catch(() => null)
		]);

		if (!boardsResponse.ok) {
			return {
				board: null,
				activeEntry: null,
				unavailable: true,
				userId: locals.user?.id ?? null
			};
		}

		const payload: unknown = await boardsResponse.json().catch(() => []);
		const boards = Array.isArray(payload)
			? payload.flatMap((item) => {
					const board = parseBoard(item);
					return board ? [board] : [];
				})
			: [];

		let activeEntry: HomeTimeEntry | null = null;
		if (activeResponse?.ok) {
			activeEntry = parseTimeEntry(await activeResponse.json().catch(() => null));
		}

		return {
			board: boards[0] ?? null,
			activeEntry,
			unavailable: false,
			userId: locals.user?.id ?? null
		};
	} catch {
		return {
			board: null,
			activeEntry: null,
			unavailable: true,
			userId: locals.user?.id ?? null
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

async function timeEntryError(response: Response): Promise<string> {
	if (response.status === 401 || response.status === 403) {
		return 'Sua sessão expirou ou você não tem permissão neste projeto.';
	}
	if (response.status === 404) {
		return 'Não há um registro de ponto em aberto para encerrar.';
	}
	if (response.status === 409) {
		return 'Você já possui um trabalho em andamento em outro projeto.';
	}
	if (response.status >= 500) {
		return 'Não foi possível registrar o ponto agora. Tente novamente em instantes.';
	}

	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string') return body.error;
		if (typeof body.detail === 'string') return body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}

	return 'Não foi possível registrar o ponto. Tente novamente.';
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

		return { message: 'Tarefa criada.', success: true };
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

		return { message: 'Tarefa movida.' };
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

		return { message: 'Responsável atualizado.' };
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

		return { message: 'Tarefa excluída.' };
	},

	start_work: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const formData = await request.formData();
		const boardId = String(formData.get('board_id') ?? '');

		if (!UUID_PATTERN.test(boardId)) {
			return fail(400, { error: 'Projeto inválido para iniciar o trabalho.' });
		}

		try {
			const response = await backendFetch('/api/v1/ponto/iniciar', token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ board_id: boardId })
			});
			if (!response.ok) {
				return fail(response.status, { error: await timeEntryError(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível iniciar o trabalho. Tente novamente.' });
		}

		return { message: 'Trabalho iniciado.' };
	},

	stop_work: async ({ locals }) => {
		const token = requireToken(locals.token);

		try {
			const response = await backendFetch('/api/v1/ponto/encerrar', token, {
				method: 'POST'
			});
			if (!response.ok) {
				return fail(response.status, { error: await timeEntryError(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível encerrar o trabalho. Tente novamente.' });
		}

		return { message: 'Trabalho encerrado.' };
	}
};
