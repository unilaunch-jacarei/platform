/**
 * Auditoria de Evidências (ADR 0002, item 7).
 *
 * As Evidências nunca aparecem na interface comum: a consulta é excepcional e
 * exclusiva do **Moderador** (`is_superuser`). O BFF valida o papel antes de
 * chamar o backend; membro/Cliente recebem acesso negado.
 */

export type AuditoriaBoardOption = { id: string; title: string };

/** `true` somente para o Moderador (`is_superuser`). */
export function isModerador(user: { is_superuser?: boolean } | null | undefined): boolean {
	return user?.is_superuser === true;
}

/**
 * Projeto auditado: o pedido via `?board=` quando acessível à Auditoria;
 * senão o primeiro Projeto da lista; `null` quando não há Projeto.
 */
export function resolveAuditoriaBoard(
	boards: AuditoriaBoardOption[],
	requestedBoardId: string | null
): AuditoriaBoardOption | null {
	if (requestedBoardId) {
		const requested = boards.find((board) => board.id === requestedBoardId);
		if (requested) return requested;
	}
	return boards[0] ?? null;
}
