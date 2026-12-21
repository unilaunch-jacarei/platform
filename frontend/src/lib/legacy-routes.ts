/**
 * Rotas legadas (ADR 0002): `/acompanhamento` e variantes viram redirecionamento
 * para a seção Métricas do Projeto pedido via `?board=` (ou `/` sem Projeto).
 * Não existe mais área de UI para "Acompanhamento" — "Evidências" é o termo
 * único e fica restrito à Auditoria do Moderador.
 *
 * Funções puras: a normalização de pathname e o destino são consumidos pelo
 * hook de redirect (`hooks.server.ts`) e pelos testes.
 */

export const ACOMPANHAMENTO_PATH = '/acompanhamento';

/**
 * Normaliza o pathname de uma variante da rota legada `/acompanhamento`
 * (com ou sem barra final, maiúsculas/minúsculas, alias histórico
 * `/acompanhamentos`). Devolve `null` para qualquer outra rota.
 */
export function normalizeAcompanhamentoPath(pathname: string): string | null {
	const cleaned = pathname.replace(/\/+$/, '').toLowerCase() || '/';
	if (cleaned === '/acompanhamento' || cleaned === '/acompanhamentos') {
		return ACOMPANHAMENTO_PATH;
	}
	return null;
}

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** Id de Projeto válido no `?board=` (UUID), ou `null`. */
export function legacyBoardId(params: URLSearchParams): string | null {
	const board = params.get('board');
	const candidate = (board ?? '').trim();
	return UUID_PATTERN.test(candidate) ? candidate : null;
}

/**
 * Destino da rota legada: `/projetos/{id}/metricas` quando há `?board={id}`
 * válido, senão `/` (sem Projeto). O redirecionamento de `?board=` para um
 * Projeto inexistente é resolvido pela própria rota de Métricas (404).
 */
export function legacyAcompanhamentoTarget(
	requestedBoardId?: string | null
): string | null {
	const boardId = (requestedBoardId ?? '').trim();
	if (UUID_PATTERN.test(boardId)) {
		return `/projetos/${encodeURIComponent(boardId)}/metricas`;
	}
	return null;
}
