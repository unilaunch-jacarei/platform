import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { parseProjetoResumo, roleForProjeto, type ProjetoResumo } from '#lib/projeto.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';
import { resolveBoardSection, sectionTabHref } from '#lib/shell.ts';
import { parseAuditLogs, parseBoardCompanionTime, type AuditLog, type BoardCompanionTime } from '#lib/metricas.ts';


/** Mensagens genéricas do Quadro (quando o backend não manda uma própria). */
const QUADRO_OVERRIDES = {
	401: 'Sua sessão expirou ou você não tem permissão neste Projeto.',
	403: 'Sua sessão expirou ou você não tem permissão neste Projeto.',
	404: 'A Tarefa selecionada não existe mais.',
	409: 'Você já tem um Ponto aberto em outro Projeto. Encerre-o antes de abrir outro.'
};
const QUADRO_FALLBACK = 'Não foi possível salvar a Tarefa. Confira os dados e tente novamente.';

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

function baseData(userId: string, notFound: boolean, unavailable: boolean) {
	return {
		projeto: null as ProjetoResumo | null,
		activeEntry: null as PontoEntry | null,
		companionTime: null as BoardCompanionTime | null,
		selectedTaskId: null as string | null,
		audit: [] as AuditLog[],
		redirectTo: null as string | null,
		userId,
		notFound,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, params, url }) => {
	const result = await loadQuadro(locals, params, url);
	if ('redirectTo' in result && result.redirectTo) {
		throw redirect(303, result.redirectTo);
	}
	return result;
};

async function loadQuadro(
	locals: App.Locals,
	params: { id: string },
	url: URL
) {
	if (!locals.token || !locals.user) redirect(303, '/login');

	// Cliente acompanha o Projeto em Métricas; o Quadro não é acessível.
	const papelConta = parsePapelConta(locals.user.papel_conta);
	if (resolveBoardSection('quadro', papelConta) !== 'quadro') {
		throw redirect(303, sectionTabHref(params.id, 'metricas'));
	}

	if (!UUID_PATTERN.test(params.id)) {
		return baseData(locals.user.id, true, false);
	}

	const requestedTask = url.searchParams.get('tarefa');
	const selectedTaskId = requestedTask && UUID_PATTERN.test(requestedTask) ? requestedTask : null;

	try {
		const [boardResponse, activeResponse] = await Promise.all([
			backendFetch(`/api/v1/boards/${params.id}`, locals.token),
			backendFetch('/api/v1/ponto/ativo', locals.token).catch(() => null)
		]);

		if (boardResponse.status === 404 || boardResponse.status === 403) {
			return baseData(locals.user.id, true, false);
		}
		if (!boardResponse.ok) {
			return baseData(locals.user.id, false, true);
		}

		const projeto = parseProjetoResumo(await boardResponse.json().catch(() => null));
		// Cliente no Projeto (papel por Projeto `viewer`) nunca edita o Quadro:
		// abre em Métricas. O `papel_conta` acima já cobre Cliente de conta.
		if (projeto && roleForProjeto(projeto, locals.user.id) === 'viewer') {
			return { redirectTo: sectionTabHref(params.id, 'metricas') };
		}
		const activeEntry =
			activeResponse?.ok === true ? parsePonto(await activeResponse.json().catch(() => null)) : null;

		// Tempo do Companion por Tarefa (fonte separada do Ponto, sem imagens)
		// e histórico de auditoria da Tarefa aberta no drawer.
		const [companionResponse, auditResponse] = await Promise.all([
			backendFetch(`/api/v1/boards/${params.id}/companion-time`, locals.token).catch(() => null),
			selectedTaskId
				? backendFetch(`/api/v1/boards/tasks/${selectedTaskId}/audit`, locals.token).catch(() => null)
				: Promise.resolve(null)
		]);

		const companionTime =
			companionResponse?.ok === true
				? parseBoardCompanionTime(await companionResponse.json().catch(() => null))
				: null;
		const audit =
			auditResponse?.ok === true
				? parseAuditLogs(await auditResponse.json().catch(() => null))
				: [];

		return {
			projeto,
			activeEntry,
			companionTime,
			selectedTaskId,
			audit,
			redirectTo: null as string | null,
			userId: locals.user.id,
			unavailable: !projeto,
			notFound: false
		};
	} catch {
		return baseData(locals.user.id, false, true);
	}
};

/** Fallback do Quadro (500 ganha a sugestão de tentar de novo). */
function quadroError(response: Response, fallback = QUADRO_FALLBACK): Promise<string> {
	const overrides = response.status >= 500
		? { ...QUADRO_OVERRIDES, 500: `${fallback} Tente novamente em instantes.` }
		: QUADRO_OVERRIDES;
	return backendError(response, fallback, overrides);
}

/** Ação do Time do Projeto (rail direito): seguir/deixar de seguir um Membro do Projeto. */
async function seguirMembro(
	locals: App.Locals,
	id: FormDataEntryValue | null,
	deixarDeSeguir: boolean
) {
	if (!locals.token) redirect(303, '/login');
	const usuarioId = String(id ?? '').trim();
	if (!UUID_PATTERN.test(usuarioId)) return fail(400, { error: 'Participante inválido.' });
	if (usuarioId === locals.user?.id) return fail(422, { error: 'Você não pode seguir a si mesmo.' });
	try {
		const response = await backendFetch(
			`/api/v1/usuarios/${usuarioId}/seguir`,
			locals.token,
			{ method: deixarDeSeguir ? 'DELETE' : 'POST' }
		);
		if (!response.ok) {
			return fail(response.status, {
				error: await backendError(
					response,
					deixarDeSeguir
						? 'Não foi possível deixar de seguir agora.'
						: 'Não foi possível seguir agora.'
				)
			});
		}
	} catch {
		return fail(503, { error: 'Não foi possível atualizar a Conexão agora. Tente novamente.' });
	}
	return { message: deixarDeSeguir ? 'Você deixou de seguir.' : 'Agora você segue esta pessoa.' };
}

async function backendText(response: Response): Promise<string> {
	let bodyError: string | null = null;
	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string') bodyError = body.error;
		else if (typeof body.detail === 'string') bodyError = body.detail;
	} catch {
		/* sem JSON */
	}
	if (bodyError) return bodyError;
	return quadroError(response);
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
				return fail(response.status, { error: await quadroError(response), values });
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
			if (!response.ok) {
				return fail(response.status, { error: await quadroError(response), taskId });
			}
		} catch {
			return fail(503, { error: 'Não foi possível mover a Tarefa. Tente novamente.' });
		}

		return { message: 'Tarefa movida.', taskId };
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
			if (!response.ok) {
				return fail(response.status, { error: await quadroError(response), taskId });
			}
		} catch {
			return fail(503, { error: 'Não foi possível definir o responsável. Tente novamente.' });
		}

		return { message: 'Responsável atualizado.', taskId };
	},

	update: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const taskId = String(formData.get('task_id') ?? '');
		const title = String(formData.get('title') ?? '').trim();
		const description = String(formData.get('description') ?? '').trim();
		const priority = String(formData.get('priority') ?? 'medium');
		const columnId = String(formData.get('column_id') ?? '');
		const rawAssignee = String(formData.get('assignee_id') ?? '');
		const dueDateRaw = String(formData.get('due_date') ?? '').trim();

		if (!UUID_PATTERN.test(taskId)) return fail(400, { error: 'Tarefa inválida.' });
		if (!title) return fail(400, { error: 'Informe um título para a Tarefa.' });
		if (title.length > 255) {
			return fail(400, { error: 'O título pode ter no máximo 255 caracteres.' });
		}
		if (!UUID_PATTERN.test(columnId)) return fail(400, { error: 'Selecione uma coluna válida.' });
		if (rawAssignee && !UUID_PATTERN.test(rawAssignee)) {
			return fail(400, { error: 'Selecione um responsável válido.' });
		}

		const payload: Record<string, unknown> = {
			title,
			description: description || null,
			priority,
			column_id: columnId,
			assignee_id: rawAssignee || null
		};
		if (dueDateRaw) {
			const due = new Date(`${dueDateRaw}T00:00:00Z`);
			if (Number.isNaN(due.getTime())) {
				return fail(400, { error: 'Informe uma data de prazo válida.' });
			}
			payload.due_date = due.toISOString();
		} else {
			payload.due_date = null;
		}

		try {
			const response = await backendFetch(`/api/v1/boards/tasks/${taskId}`, locals.token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify(payload)
			});
			if (!response.ok) {
				return fail(response.status, { error: await quadroError(response), taskId });
			}
		} catch {
			return fail(503, { error: 'Não foi possível salvar a Tarefa. Tente novamente.' });
		}

		return { message: 'Tarefa atualizada.', taskId };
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
			if (!response.ok) {
				return fail(response.status, { error: await quadroError(response), taskId });
			}
		} catch {
			return fail(503, { error: 'Não foi possível excluir a Tarefa. Tente novamente.' });
		}

		return { message: 'Tarefa excluída.', deletedTaskId: taskId };
	},

	start_work: async ({ locals, params }) => {
		if (!locals.token) redirect(303, '/login');
		if (!UUID_PATTERN.test(params.id)) {
			return fail(400, { error: 'Projeto inválido.' });
		}

		try {
			const response = await backendFetch('/api/v1/ponto/iniciar', locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ board_id: params.id })
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendText(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível iniciar o Ponto agora. Tente novamente.' });
		}

		return { message: 'Ponto aberto neste Projeto.' };
	},

	stop_work: async ({ locals }) => {
		if (!locals.token) redirect(303, '/login');

		try {
			const response = await backendFetch('/api/v1/ponto/encerrar', locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' }
			});
			if (!response.ok) {
				return fail(response.status, { error: await backendText(response) });
			}
		} catch {
			return fail(503, { error: 'Não foi possível encerrar o Ponto agora. Tente novamente.' });
		}

		return { message: 'Ponto encerrado.' };
	},

	seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguirMembro(locals, formData.get('usuario_id'), false);
	},

	deixar_de_seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguirMembro(locals, formData.get('usuario_id'), true);
	}
};
