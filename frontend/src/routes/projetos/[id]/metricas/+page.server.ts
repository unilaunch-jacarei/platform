import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseProjetoResumo, type ProjetoResumo } from '#lib/projeto.ts';
import {
	parseBoardCompanionTime,
	parseCandidaturas,
	parseCandidates,
	type BoardCompanionTime,
	type Candidato,
	type Candidatura
} from '#lib/metricas.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function emptyData(userId: string, notFound: boolean, unavailable: boolean) {
	return {
		projeto: null as ProjetoResumo | null,
		companionTime: null as BoardCompanionTime | null,
		candidaturas: [] as Candidatura[],
		candidatos: [] as Candidato[],
		candidaturasAvailable: false,
		userId,
		notFound,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, params }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	if (!UUID_PATTERN.test(params.id)) {
		return emptyData(locals.user.id, true, false);
	}

	try {
		const [boardResponse, companionResponse, candidaturasResponse, candidatosResponse] =
			await Promise.all([
				backendFetch(`/api/v1/boards/${params.id}`, locals.token),
				backendFetch(`/api/v1/boards/${params.id}/companion-time`, locals.token).catch(
					() => null
				),
				backendFetch(`/api/v1/contratacao/boards/${params.id}/candidaturas`, locals.token).catch(
					() => null
				),
				backendFetch(`/api/v1/contratacao/boards/${params.id}/candidatos`, locals.token).catch(
					() => null
				)
			]);

		if (boardResponse.status === 404 || boardResponse.status === 403) {
			return emptyData(locals.user.id, true, false);
		}
		if (!boardResponse.ok) {
			return emptyData(locals.user.id, false, true);
		}

		const projeto = parseProjetoResumo(await boardResponse.json().catch(() => null));
		if (!projeto) {
			return emptyData(locals.user.id, false, true);
		}

		const companionTime =
			companionResponse?.ok === true
				? parseBoardCompanionTime(await companionResponse.json().catch(() => null))
				: null;
		// Candidaturas só aparecem quando há listagem (membro+); Cliente/viewer
		// recebe 403 e o funil simplesmente não é exibido.
		const candidaturas =
			candidaturasResponse?.ok === true
				? parseCandidaturas(await candidaturasResponse.json().catch(() => null))
				: [];
		const candidatos =
			candidatosResponse?.ok === true
				? parseCandidates(await candidatosResponse.json().catch(() => null))
				: [];

		return {
			projeto,
			companionTime,
			candidaturas,
			candidatos,
			candidaturasAvailable: candidaturasResponse?.ok === true,
			userId: locals.user.id,
			unavailable: false,
			notFound: false
		};
	} catch {
		return emptyData(locals.user.id, false, true);
	}
};
