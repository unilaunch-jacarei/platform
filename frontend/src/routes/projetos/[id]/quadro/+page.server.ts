import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseProjetoResumo, type ProjetoResumo } from '#lib/projeto.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';
import { resolveBoardSection, sectionTabHref } from '#lib/shell.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

type PontoEntry = {
	id: string;
	boardId: string;
	boardTitle: string | null;
	startedAt: string;
	durationSeconds: number;
};

function parsePonto(payload: unknown): PontoEntry | null {
	if (!payload || typeof payload !== 'object') return null;
	const entry = payload as Record<string, unknown>;
	if (typeof entry.id !== 'string' || typeof entry.board_id !== 'string') return null;
	return {
		id: entry.id,
		boardId: entry.board_id,
		boardTitle: typeof entry.board_title === 'string' ? entry.board_title : null,
		startedAt: typeof entry.started_at === 'string' ? entry.started_at : '',
		durationSeconds:
			typeof entry.duration_seconds === 'number' ? entry.duration_seconds : 0
	};
}

export const load: PageServerLoad = async ({ locals, params }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	// Cliente acompanha o Projeto em Métricas; o Quadro não é acessível.
	const papelConta = parsePapelConta(locals.user.papel_conta);
	if (resolveBoardSection('quadro', papelConta) !== 'quadro') {
		throw redirect(303, sectionTabHref(params.id, 'metricas'));
	}

	if (!UUID_PATTERN.test(params.id)) {
		return {
			projeto: null as ProjetoResumo | null,
			activeEntry: null as PontoEntry | null,
			unavailable: false,
			notFound: true,
			userId: locals.user.id
		};
	}

	try {
		const [boardResponse, activeResponse] = await Promise.all([
			backendFetch(`/api/v1/boards/${params.id}`, locals.token),
			backendFetch('/api/v1/ponto/ativo', locals.token).catch(() => null)
		]);

		if (boardResponse.status === 404 || boardResponse.status === 403) {
			return {
				projeto: null as ProjetoResumo | null,
				activeEntry: null as PontoEntry | null,
				unavailable: false,
				notFound: true,
				userId: locals.user.id
			};
		}
		if (!boardResponse.ok) {
			return {
				projeto: null as ProjetoResumo | null,
				activeEntry: null as PontoEntry | null,
				unavailable: true,
				notFound: false,
				userId: locals.user.id
			};
		}

		const projeto = parseProjetoResumo(await boardResponse.json().catch(() => null));
		const activeEntry =
			activeResponse?.ok === true ? parsePonto(await activeResponse.json().catch(() => null)) : null;

		return {
			projeto,
			activeEntry,
			unavailable: false,
			notFound: false,
			userId: locals.user.id
		};
	} catch {
		return {
			projeto: null as ProjetoResumo | null,
			activeEntry: null as PontoEntry | null,
			unavailable: true,
			notFound: false,
			userId: locals.user.id
		};
	}
};

async function backendError(response: Response): Promise<string> {
	if (response.status === 401 || response.status === 403) {
		return 'Sua sessão expirou ou você não tem permissão neste Projeto.';
	}
	if (response.status === 404) {
		return 'A Tarefa selecionada não existe mais.';
	}
	if (response.status >= 500) {
		return 'Não foi possível salvar a Tarefa agora. Tente novamente em instantes.';
	}
	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string') return body.error;
		if (typeof body.detail === 'string') return body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}
	return 'Não foi possível salvar a Tarefa. Confira os dados e tente novamente.';
}

export const actions: Actions = {
	create: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const title = String(formData.get('title') ?? '').trim();
		const description = String(formData.get('description') ?? '').trim();
		const columnId = String(formData.get('column_id') ?? '');
		const rawAssignee = String(formData.get('assignee_id') ?? '');
		const priority = String(formData.get('priority') ?? 'medium');
		const values = { title, description, column_id: columnId, priority, assignee_id: rawAssignee };

		if (!title) return fail(400, { error: 'Informe um título para a Tarefa.', values });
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
			const response = await backendFetch('/api/v1/boards/tasks', locals.token, {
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
				error: 'Não foi possível conectar ao serviço de Tarefas. Tente novamente.',
				values
			});
		}

		return { message: 'Tarefa criada.', success: true };
	},

	move: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');
		const columnId = String(formData.get('column_id') ?? '');

		if (!UUID_PATTERN.test(taskId) || !UUID_PATTERN.test(columnId)) {
			return fail(400, { error: 'Movimentação inválida.' });
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, locals.token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ column_id: columnId })
			});
			if (!response.ok) return fail(response.status, { error: await backendError(response) });
		} catch {
			return fail(503, { error: 'Não foi possível mover a Tarefa. Tente novamente.' });
		}

		return { message: 'Tarefa movida.' };
	},

	assign: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');
		const rawAssignee = String(formData.get('assignee_id') ?? '');

		if (!UUID_PATTERN.test(taskId)) return fail(400, { error: 'Tarefa inválida.' });
		if (rawAssignee && !UUID_PATTERN.test(rawAssignee)) {
			return fail(400, { error: 'Responsável inválido.' });
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, locals.token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ assignee_id: rawAssignee || null })
			});
			if (!response.ok) return fail(response.status, { error: await backendError(response) });
		} catch {
			return fail(503, { error: 'Não foi possível definir o responsável. Tente novamente.' });
		}

		return { message: 'Responsável atualizado.' };
	},

	delete: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');

		if (!UUID_PATTERN.test(taskId)) return fail(400, { error: 'Tarefa inválida.' });

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, locals.token, {
				method: 'DELETE'
			});
			if (!response.ok) return fail(response.status, { error: await backendError(response) });
		} catch {
			return fail(503, { error: 'Não foi possível excluir a Tarefa. Tente novamente.' });
		}

		return { message: 'Tarefa excluída.' };
	}
};
