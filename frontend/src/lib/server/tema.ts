import { temaDoDocumento, TEMA_PADRAO, type Tema } from '#lib/preferencias.ts';
import { backendFetch } from './backend.ts';

/**
 * Lê o tema da conta para injetá-lo no documento antes do primeiro desenho.
 * Qualquer falha cai no tema padrão, sem impedir a página de carregar.
 */
export async function temaDoDocumentoDaConta(token: string | undefined): Promise<Tema> {
	if (!token) return TEMA_PADRAO;

	try {
		const resposta = await backendFetch('/api/v1/usuarios/me/preferencias', token);
		if (!resposta.ok) return TEMA_PADRAO;
		return temaDoDocumento(await resposta.json().catch(() => null));
	} catch {
		return TEMA_PADRAO;
	}
}
