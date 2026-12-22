import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { legacyAcompanhamentoTarget, legacyBoardId } from '#lib/legacy-routes.ts';

/**
 * Rota legada `/acompanhamento`: aponta para Métricas do Projeto pedido via
 * `?board=` e, sem Projeto, para `/`. O redirect normal das variantes
 * (barra final, maiúsculas, `/acompanhamentos`) acontece no `hooks.server.ts`;
 * este `load` cobre o acesso direto à rota.
 */
export const load: PageServerLoad = ({ url }) => {
	throw redirect(303, legacyAcompanhamentoTarget(legacyBoardId(url.searchParams)) ?? '/');
};
