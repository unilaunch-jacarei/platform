import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';
import {
	parseMinhasCandidaturas,
	parseOportunidadesQuery,
	parseVitrineVagas,
	type Candidatura,
	type OportunidadesFiltro,
	type Vaga
} from '#lib/vagas.ts';

function emptyData(
	userId: string,
	papelConta: string,
	projeto: string | null,
	q: string,
	filtro: OportunidadesFiltro,
	unavailable: boolean
) {
	return {
		vagas: [] as Vaga[],
		minhasCandidaturas: [] as Candidatura[],
		candidaturasAvailable: false,
		userId,
		papelConta,
		projetoSelecionado: projeto,
		searchQuery: q,
		filtroAtivo: filtro,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	const papelConta = parsePapelConta(locals.user.papel_conta);
	const query = parseOportunidadesQuery(url.searchParams);
	const projetoSelecionado = query.projeto;

	try {
		const [vagasResponse, candidaturasResponse] = await Promise.all([
			backendFetch('/api/v1/vagas', locals.token),
			backendFetch('/api/v1/candidaturas', locals.token).catch(() => null)
		]);

		if (!vagasResponse.ok) {
			return emptyData(locals.user.id, papelConta, projetoSelecionado, query.q, query.filtro, true);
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
			searchQuery: query.q,
			filtroAtivo: query.filtro,
			unavailable: false
		};
	} catch {
		return emptyData(locals.user.id, papelConta, projetoSelecionado, query.q, query.filtro, true);
	}
};

/** Mensagens genéricas da Candidatura (quando o backend não manda uma própria). */
const CANDIDATURA_OVERRIDES = {
	404: 'Esta Vaga não existe mais.',
	409: 'Você já se candidatou a esta Vaga.'
};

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
					error: await backendError(response, 'Não foi possível enviar sua Candidatura.', CANDIDATURA_OVERRIDES),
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
					error: await backendError(response, 'Não foi possível retirar sua Candidatura.', CANDIDATURA_OVERRIDES)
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
