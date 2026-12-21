import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { landingPathForBoard } from '#lib/shell.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';

/**
 * `/projetos/{id}` não tem página própria: abre em **Quadro** para
 * Gerente/Desenvolvedor e em **Métricas** para Cliente (ADR 0002).
 * Links `?tarefa=` (Tarefa aberta no drawer) chegam ao Quadro do Projeto.
 */
export const load: PageServerLoad = ({ locals, params, url }) => {
	if (!locals.user) redirect(303, '/login');
	const papelConta = parsePapelConta(locals.user.papel_conta);
	const target = landingPathForBoard(params.id, papelConta);
	const tarefa = url.searchParams.get('tarefa');
	const query = tarefa && target.endsWith('/quadro') ? `?tarefa=${encodeURIComponent(tarefa)}` : '';
	throw redirect(303, `${target}${query}`);
};
