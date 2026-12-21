import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

/**
 * `/auditoria/evidencias` é a consulta excepcional das Evidências pelo
 * Moderador (ADR 0002, item 7). O gate é `is_superuser`; a página mínima será
 * completada no ticket de Auditoria (#181).
 */
export const load: PageServerLoad = ({ locals }) => {
	if (!locals.user?.is_superuser) {
		throw error(403, 'Acesso restrito ao Moderador.');
	}
	return { isSuperuser: true };
};
