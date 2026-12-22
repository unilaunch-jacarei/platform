/**
 * **Ativos agora** (GLOSSARY): seção do rail direito do Início e de
 * Oportunidades que exibe as **Conexões** e colegas de **Projeto** com
 * **Presença** ao vivo vinda de `GET /api/v1/presenca/ativos`.
 */

import type { ConexoesResumo } from './conexoes.ts';
import { presencaPublicToDotState, type PresencaAtivo } from './presenca.ts';

export type AtivoAgora = {
	id: string;
	label: string;
	state: 'online' | 'focused' | 'offline';
	statusLabel: string;
	ativo?: boolean;
	activity?: string | null;
	projetoId?: string | null;
	projetoTitulo?: string | null;
	papelConta?: string | null;
	seguindo?: boolean;
	meSegue?: boolean;
	colega?: boolean;
};

export const NAO_COMPARTILHADA_LABEL = 'Offline';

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
 * Monta a lista de Ativos agora a partir de `GET /api/v1/presenca/ativos`
 * (presença real de Conexões e colegas de Projeto).
 */
export function buildAtivosAgoraFromPresenca(presencas: PresencaAtivo[]): AtivoAgora[] {
	return presencas.map((item) => {
		const dot = presencaPublicToDotState(item.estado);
		const state: AtivoAgora['state'] = dot === 'invisible' ? 'offline' : dot;
		const statusLabel = item.ativo
			? (item.atividade ?? (state === 'focused' ? 'Focado' : 'Online'))
			: 'Offline';
		return {
			id: item.usuario_id,
			label: item.nome.trim() || 'Participante',
			state,
			statusLabel,
			ativo: item.ativo,
			activity: item.atividade,
			projetoId: item.projeto_id,
			projetoTitulo: item.projeto_titulo,
			papelConta: item.papel_conta,
			seguindo: item.seguindo,
			meSegue: item.me_segue,
			colega: item.colega
		};
	});
}

/**
 * Fallback compatível com callers que passam apenas `conexoes` (sem payload
 * de presença ao vivo ainda). Nunca inventa estado online.
 */
export function buildAtivosAgora(conexoes: ConexoesResumo): AtivoAgora[] {
	const seguindoIds = new Set(conexoes.seguindo.map((u) => u.id));
	const seguidoresIds = new Set(conexoes.seguidores.map((u) => u.id));
	const colegasIds = new Set(conexoes.colegas.map((u) => u.id));
	const vistos = new Set<string>();
	const ativos: AtivoAgora[] = [];
	for (const usuario of [...conexoes.seguindo, ...conexoes.seguidores, ...conexoes.colegas]) {
		if (vistos.has(usuario.id)) continue;
		vistos.add(usuario.id);
		ativos.push({
			id: usuario.id,
			label: usuario.nome?.trim() || usuario.email,
			state: 'offline',
			statusLabel: NAO_COMPARTILHADA_LABEL,
			ativo: false,
			activity: null,
			projetoId: null,
			projetoTitulo: null,
			seguindo: seguindoIds.has(usuario.id),
			meSegue: seguidoresIds.has(usuario.id),
			colega: colegasIds.has(usuario.id)
		});
	}
	return ativos;
}

/** Divide a lista em ativos ao vivo, offline e sugestões de colegas para seguir. */
export function splitAtivosAgora(ativos: AtivoAgora[]): {
	online: AtivoAgora[];
	offline: AtivoAgora[];
	sugestoes: AtivoAgora[];
} {
	const online: AtivoAgora[] = [];
	const offline: AtivoAgora[] = [];
	const sugestoes: AtivoAgora[] = [];

	for (const ativo of ativos) {
		const isOnline = ativo.ativo === true || ativo.state === 'online' || ativo.state === 'focused';
		if (isOnline) {
			online.push(ativo);
		} else if (ativo.colega === true && ativo.seguindo === false) {
			sugestoes.push(ativo);
		} else {
			offline.push(ativo);
		}
	}

	return { online, offline, sugestoes };
}
