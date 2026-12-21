/**
 * Helpers compartilhados para os `+page.server.ts` que falam com o backend:
 * validação de UUID e leitura da mensagem de erro devolvida pela API.
 */

/** UUID v1–v5 (mesmo formato dos ids do backend). */
export const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/**
 * Mensagem de erro exibida ao usuário. O backend manda mensagens em PT-BR
 * (ex.: "Apenas Desenvolvedores podem se candidatar a Vagas"); só caímos na
 * mensagem genérica quando o corpo não traz uma.
 *
 * `overrides` permite que cada rota troque a mensagem genérica por status
 * (ex.: 409 da Candidatura vs. 409 do Ponto).
 */
export async function backendError(
	response: Response,
	fallback: string,
	overrides: Partial<Record<number, string>> = {}
): Promise<string> {
	let bodyError: string | null = null;
	try {
		const body = (await response.json()) as { error?: unknown; detail?: unknown };
		if (typeof body.error === 'string' && body.error.trim()) bodyError = body.error;
		else if (typeof body.detail === 'string' && body.detail.trim()) bodyError = body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}
	// Status que a rota quer explicar contextualmente ganham antes do texto cru.
	const override = overrides[response.status];
	if (override) return override;
	if (bodyError) return bodyError;
	if (response.status === 401 || response.status === 403) {
		return 'Sua sessão expirou ou você não tem permissão para esta ação.';
	}
	if (response.status === 404) return 'Este registro não existe mais.';
	if (response.status >= 500) return `${fallback} Tente novamente em instantes.`;
	return fallback;
}
