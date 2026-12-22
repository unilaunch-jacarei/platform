import type { LayoutServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseProjetoResumo, parseProjetosOptions, type ProjetoResumo } from '#lib/projeto.ts';
import { parsePresenca, parsePresencaAtivos, type PresencaAtivo, type PresencaPreference } from '#lib/presenca.ts';
import { parseConexoesResumo } from '#lib/ativos.ts';
import type { ConexaoUsuario, ConexoesResumo, VinculoMembro } from '#lib/conexoes.ts';
import { CONEXOES_DEPENDENCY, parseConexaoEstado } from '#lib/conexoes.ts';
import { parseCreditSaldoOrNull } from '#lib/badges.ts';

export type ActivePonto = {
	boardId: string;
	boardTitle: string | null;
	startedAt: string;
};

/** Resumo do Projeto ativo para o rail direito (Time do projeto e pulso). */
export type ProjetoShell = {
	boardId: string;
	projeto: ProjetoResumo;
	/** Nomes dos colegas de Projeto (exclui o próprio participante). */
	colleagues: string[];
	/** Estado de vínculo por Membro do Projeto (chave: userId), p/ o botão Seguir. */
	vinculos: Record<string, VinculoMembro>;
};

const BOARD_ID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function parseActivePonto(payload: unknown): ActivePonto | null {
	if (!payload || typeof payload !== 'object') return null;
	const entry = payload as Record<string, unknown>;
	if (typeof entry.board_id !== 'string') return null;
	return {
		boardId: entry.board_id,
		boardTitle: typeof entry.board_title === 'string' ? entry.board_title : null,
		startedAt: typeof entry.started_at === 'string' ? entry.started_at : ''
	};
}

async function buildProjetoShell(
	response: Response | null,
	token: string,
	currentUserId: string
): Promise<ProjetoShell | null> {
	if (!response || !response.ok) return null;
	const projeto = parseProjetoResumo(await response.json().catch(() => null));
	if (!projeto) return null;

	// Estado de vínculo com cada Membro do Projeto (fora o usuário atual):
	// `GET /api/v1/usuarios/{id}/conexoes`. Fetch no servidor (BFF), tolerante a falha.
	const membros = projeto.members.filter((member) => member.userId !== currentUserId);
	const estados = await Promise.all(
		membros.map(async (member) => {
			const estadoResponse = await backendFetch(
				`/api/v1/usuarios/${encodeURIComponent(member.userId)}/conexoes`,
				token
			).catch(() => null);
			if (!estadoResponse || !estadoResponse.ok) return [member.userId, null] as const;
			const estado = parseConexaoEstado(await estadoResponse.json().catch(() => null));
			return [member.userId, estado] as const;
		})
	);
	const vinculos: Record<string, VinculoMembro> = {};
	for (const [userId, estado] of estados) {
		vinculos[userId] = {
			seguindo: estado?.seguindo === true,
			meSegue: estado?.me_segue === true,
			colega: estado?.colegas === true
		};
	}

	return {
		boardId: projeto.id,
		projeto,
		colleagues: membros.map((member) => member.label),
		vinculos
	};
}

/**
 * Dados do shell autenticado (rail esquerdo: Projetos + Ponto ativo; rail
 * direito: Projeto ativo). Falhas de rede não derrubam a página: o shell
 * mostra estados vazios honestos.
 */
export const load: LayoutServerLoad = async ({ depends, locals, url }) => {
	depends(CONEXOES_DEPENDENCY);
	const user = locals.user ?? null;
	if (!user || !locals.token) {
		return {
			user: null,
			userId: null,
			projetos: [],
			activePonto: null,
			projetoShell: null,
			presenca: 'online' as PresencaPreference,
			conexoes: [] as ConexaoUsuario[],
			conexoesResumo: null as ConexoesResumo | null,
			presencas: [] as PresencaAtivo[],
			creditosSaldo: null as number | null
		};
	}

	const boardMatch = /^\/projetos\/([^/]+)/.exec(url.pathname);
	const requestedBoardId = boardMatch ? decodeURIComponent(boardMatch[1]) : null;
	const canFetchBoard = requestedBoardId !== null && BOARD_ID_PATTERN.test(requestedBoardId);

	try {
		// Ordem das respostas espelha a ordem dos fetches (boards, ponto, presença,
		// conexões, presença de terceiros, Projeto, saldo de Créditos).
		const [
			boardsResponse,
			activeResponse,
			presencaResponse,
			conexoesResponse,
			presencasAtivosResponse,
			boardResponse,
			creditosResponse
		] = await Promise.all([
			backendFetch('/api/v1/boards', locals.token),
			backendFetch('/api/v1/ponto/ativo', locals.token).catch(() => null),
			backendFetch('/api/v1/usuarios/me/presenca', locals.token).catch(() => null),
			backendFetch('/api/v1/usuarios/me/conexoes', locals.token).catch(() => null),
			backendFetch('/api/v1/presenca/ativos', locals.token).catch(() => null),
			canFetchBoard
				? backendFetch(`/api/v1/boards/${requestedBoardId}`, locals.token).catch(() => null)
				: Promise.resolve(null),
			backendFetch('/api/v1/creditos/saldo', locals.token).catch(() => null)
		]);

		const projetos = boardsResponse.ok
			? parseProjetosOptions(await boardsResponse.json().catch(() => []))
			: [];
		const activePonto =
			activeResponse?.ok === true
				? parseActivePonto(await activeResponse.json().catch(() => null))
				: null;

		const projetoShell = await buildProjetoShell(boardResponse, locals.token, user.id);

		const presenca =
			presencaResponse?.ok === true
				? (parsePresenca(await presencaResponse.json().catch(() => null)) ?? 'online')
				: ('online' as PresencaPreference);
		const conexoesResumo =
			conexoesResponse?.ok === true
				? parseConexoesResumo(await conexoesResponse.json().catch(() => null))
				: null;
		const conexoes = conexoesResumo
			? [
					...conexoesResumo.seguindo,
					...conexoesResumo.seguidores,
					...conexoesResumo.colegas
				]
			: [];
		const presencas =
			presencasAtivosResponse?.ok === true
				? parsePresencaAtivos(await presencasAtivosResponse.json().catch(() => []))
				: [];
		const creditosSaldo =
			creditosResponse?.ok === true
				? parseCreditSaldoOrNull(await creditosResponse.json().catch(() => null))
				: null;

		return {
			user,
			userId: user.id,
			projetos,
			activePonto,
			projetoShell,
			presenca,
			conexoes,
			conexoesResumo,
			presencas,
			creditosSaldo
		};
	} catch {
		return {
			user,
			userId: user.id,
			projetos: [],
			activePonto: null,
			projetoShell: null,
			presenca: 'online' as PresencaPreference,
			conexoes: [] as ConexaoUsuario[],
			conexoesResumo: null as ConexoesResumo | null,
			presencas: [] as PresencaAtivo[],
			creditosSaldo: null as number | null
		};
	}
};
