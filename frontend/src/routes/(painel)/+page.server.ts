import { redirect } from '@sveltejs/kit';
import { parseBadgeOverview } from '#lib/badges.ts';
import { parseHourTotals } from '#lib/hours.ts';
import { backendFetch } from '#lib/server/backend.ts';
import type { PageServerLoad } from './$types';

async function consultar(caminho: string, token: string): Promise<unknown> {
	try {
		const resposta = await backendFetch(caminho, token);
		return resposta.ok ? await resposta.json() : null;
	} catch {
		return null;
	}
}

export const load: PageServerLoad = async ({ locals }) => {
	if (!locals.token) redirect(303, '/login');
	const [horas, colecao] = await Promise.all([
		consultar('/api/v1/companion/hours', locals.token),
		consultar('/api/v1/badges/me/progresso', locals.token)
	]);
	const conquistas = parseBadgeOverview(colecao)?.achievements.filter(item => item.award_id);
	return {
		segundos: Array.isArray(horas)
			? parseHourTotals(horas).reduce((total, item) => total + item.total_duration_seconds, 0)
			: null,
		totalConquistas: conquistas?.length ?? null,
		medalhas: conquistas?.slice(0, 4).map(item => item.badge) ?? []
	};
};
