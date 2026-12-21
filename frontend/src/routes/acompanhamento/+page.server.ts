import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseProjetosOptions } from '#lib/projeto.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/**
 * Rota legada `/acompanhamento`: redireciona para `/projetos/{id}/metricas`
 * (o Projeto pedido via `?board=`; senão o primeiro Projeto acessível) ou
 * para `/` quando não há Projeto.
 */
export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	const requested = url.searchParams.get('board');
	if (requested && UUID_PATTERN.test(requested)) {
		throw redirect(303, `/projetos/${requested}/metricas`);
	}

	let firstBoardId: string | null = null;
	try {
		const response = await backendFetch('/api/v1/boards', locals.token);
		if (response.ok) {
			firstBoardId = parseProjetosOptions(await response.json().catch(() => []))[0]?.id ?? null;
		}
	} catch {
		firstBoardId = null;
	}

	throw redirect(303, firstBoardId ? `/projetos/${firstBoardId}/metricas` : '/');
};
