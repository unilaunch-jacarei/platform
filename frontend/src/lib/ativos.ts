/**
 * **Ativos agora** (GLOSSARY): seção do rail direito do Início que lista as
 * **Conexões** (quem eu sigo, quem me segue e colegas de Projeto).
 *
 * Ainda não existe endpoint de presença de terceiros, então nenhum contato
 * recebe estado "online" inventado: todos aparecem com estado neutro
 * ("Presença não compartilhada"). Ver ADR 0002, item 6.
 */

import type { ConexoesResumo } from './conexoes.ts';

export type AtivoAgora = {
	id: string;
	label: string;
	/** Estado neutro: nunca "online" até existir presença de terceiros. */
	state: 'offline';
	statusLabel: string;
};

export const NAO_COMPARTILHADA_LABEL = 'Presença não compartilhada';

/** Texto da seção enquanto a presença de terceiros não existe. */
export const ATIVOS_NEUTROS_NOTA =
	'A Presença ao vivo das suas Conexões ainda não está disponível. Até lá, os estados ficam neutros — nada de "online" inventado.';

/** `GET /api/v1/usuarios/me/conexoes` → resumo validado de forma defensiva. */
export function parseConexoesResumo(payload: unknown): ConexoesResumo | null {
	if (!payload || typeof payload !== 'object') return null;
	const body = payload as Record<string, unknown>;
	const listas = [body.seguindo, body.seguidores, body.colegas];
	if (!listas.every(Array.isArray)) return null;

	const parseLista = (value: unknown[]) =>
		value.flatMap((item) => {
			if (!item || typeof item !== 'object') return [];
			const usuario = item as Record<string, unknown>;
			if (typeof usuario.id !== 'string' || typeof usuario.email !== 'string') return [];
			return [
				{
					id: usuario.id,
					email: usuario.email,
					nome: typeof usuario.nome === 'string' ? usuario.nome : null
				}
			];
		});

	return {
		seguindo: parseLista(body.seguindo as unknown[]),
		seguidores: parseLista(body.seguidores as unknown[]),
		colegas: parseLista(body.colegas as unknown[])
	};
}

/**
 * Monta a lista de Ativos agora a partir das Conexões: quem eu sigo, quem me
 * segue e colegas de Projeto, sem repetir o mesmo participante. Todos com
 * estado neutro — sem presença de terceiros, sem inventar "online".
 */
export function buildAtivosAgora(conexoes: ConexoesResumo): AtivoAgora[] {
	const vistos = new Set<string>();
	const ativos: AtivoAgora[] = [];
	for (const usuario of [...conexoes.seguindo, ...conexoes.seguidores, ...conexoes.colegas]) {
		if (vistos.has(usuario.id)) continue;
		vistos.add(usuario.id);
		ativos.push({
			id: usuario.id,
			label: usuario.nome?.trim() || usuario.email,
			state: 'offline',
			statusLabel: NAO_COMPARTILHADA_LABEL
		});
	}
	return ativos;
}
