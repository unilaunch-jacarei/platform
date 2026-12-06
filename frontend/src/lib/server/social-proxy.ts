import { backendFetch } from '#lib/server/backend.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isUuid(value: string | undefined): boolean {
	return typeof value === 'string' && UUID_PATTERN.test(value);
}

/** Encaminha a requisição autenticada (cookie) para o backend e devolve JSON. */
export async function forwardJson(
	token: string | undefined,
	backendPath: string,
	request: Request
): Promise<Response> {
	if (!token) {
		return Response.json({ error: 'não autenticado' }, { status: 401 });
	}

	try {
		const init: RequestInit = { method: request.method };
		if (request.method !== 'GET') {
			init.headers = { 'content-type': 'application/json' };
			init.body = await request.text();
		}

		const response = await backendFetch(backendPath, token, init);
		const body = await response.json().catch(() => ({ error: 'resposta inválida do backend' }));

		return Response.json(body, {
			status: response.status,
			headers: { 'cache-control': 'no-store' }
		});
	} catch {
		return Response.json(
			{ error: 'serviço indisponível no momento' },
			{ status: 503, headers: { 'cache-control': 'no-store' } }
		);
	}
}
