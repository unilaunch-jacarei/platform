import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { landingPathForBoard } from '#lib/shell.ts';
import { parsePapelConta } from '#lib/papel-conta.ts';

/**
 * `/projetos/{id}` não tem página própria: abre em **Quadro** para
 * Gerente/Desenvolvedor e em **Métricas** para Cliente (ADR 0002).
 */
export const load: PageServerLoad = ({ locals, params }) => {
	if (!locals.user) redirect(303, '/login');
	const papelConta = parsePapelConta(locals.user.papel_conta);
	throw redirect(303, landingPathForBoard(params.id, papelConta));
};
