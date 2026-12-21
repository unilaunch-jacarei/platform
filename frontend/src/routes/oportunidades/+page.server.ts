import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';
import { parseMinhasCandidaturas, parseVitrineVagas, type Candidatura, type Vaga } from '#lib/vagas.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function emptyData(userId: string, papelConta: string, projeto: string | null, unavailable: boolean) {
	return {
		vagas: [] as Vaga[],
		minhasCandidaturas: [] as Candidatura[],
		candidaturasAvailable: false,
		userId,
		papelConta,
		projetoSelecionado: projeto,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	const papelConta = parsePapelConta(locals.user.papel_conta);
	const selected = url.searchParams.get('projeto');
	const projetoSelecionado = selected && UUID_PATTERN.test(selected) ? selected : null;

	try {
		const [vagasResponse, candidaturasResponse] = await Promise.all([
			backendFetch('/api/v1/vagas', locals.token),
			backendFetch('/api/v1/candidaturas', locals.token).catch(() => null)
		]);

		if (!vagasResponse.ok) {
			return emptyData(locals.user.id, papelConta, projetoSelecionado, true);
		}

		const vagas = parseVitrineVagas(await vagasResponse.json().catch(() => null));
		const minhasCandidaturas =
			candidaturasResponse?.ok === true
				? parseMinhasCandidaturas(await candidaturasResponse.json().catch(() => null))
				: [];

		return {
			vagas,
			minhasCandidaturas,
			candidaturasAvailable: candidaturasResponse?.ok === true,
			userId: locals.user.id,
			papelConta,
			projetoSelecionado,
			unavailable: false
		};
	} catch {
		return emptyData(locals.user.id, papelConta, projetoSelecionado, true);
	}
};

/**
 * Mensagem exibida ao usuário. O backend manda mensagens em PT-BR (ex.:
 * "Apenas Desenvolvedores podem se candidatar a Vagas"); só caímos na
 * mensagem genérica quando o corpo não traz uma.
 */
async function backendError(response: Response, fallback: string): Promise<string> {
	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string' && body.error.trim()) return body.error;
		if (typeof body.detail === 'string' && body.detail.trim()) return body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}
	if (response.status === 401 || response.status === 403) {
		return 'Sua sessão expirou ou você não tem permissão para esta ação.';
	}
	if (response.status === 404) return 'Esta Vaga não existe mais.';
	if (response.status === 409) return 'Você já se candidatou a esta Vaga.';
	if (response.status >= 500) return `${fallback} Tente novamente em instantes.`;
	return fallback;
}

export const actions: Actions = {
	candidatar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const vagaId = String(formData.get('vaga_id') ?? '');
		const mensagem = String(formData.get('mensagem') ?? '').trim();

		if (!UUID_PATTERN.test(vagaId)) return fail(400, { error: 'Vaga inválida.', vagaId: null });
		if (mensagem.length > 2000) {
			return fail(400, {
				error: 'A mensagem pode ter no máximo 2000 caracteres.',
				vagaId
			});
		}

		try {
			const response = await backendFetch(`/api/v1/vagas/${vagaId}/candidaturas`, locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ mensagem: mensagem || null })
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível enviar sua Candidatura.'),
					vagaId
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível enviar sua Candidatura agora. Tente novamente.',
				vagaId
			});
		}

		return { message: 'Candidatura enviada!', success: true, vagaId };
	},

	retirar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const candidaturaId = String(formData.get('candidatura_id') ?? '');

		if (!UUID_PATTERN.test(candidaturaId)) {
			return fail(400, { error: 'Candidatura inválida.' });
		}

		try {
			const response = await backendFetch(`/api/v1/candidaturas/${candidaturaId}`, locals.token, {
				method: 'DELETE'
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível retirar sua Candidatura.')
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível retirar sua Candidatura agora. Tente novamente.'
			});
		}

		return { message: 'Candidatura retirada.', success: true };
	}
};
