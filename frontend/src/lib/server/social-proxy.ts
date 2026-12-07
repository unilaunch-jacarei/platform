import { createClientIpHeaders } from '#lib/server/client-ip.ts';
import { UUID_PATTERN } from '#lib/server/companion-proxy.ts';

export type BackendForwarder = (
	path: string,
	token: string,
	init?: RequestInit
) => Promise<Response>;

export function isUuid(value: string | undefined): boolean {
	return typeof value === 'string' && UUID_PATTERN.test(value);
}

/** Assina o IP do cliente quando o BFF tem o segredo interno configurado. */
export function clientIpHeaders(
	ip: string,
	secret: string | undefined
): Record<string, string> {
	if (!secret) return {};
	try {
		return createClientIpHeaders(ip, secret);
	} catch {
		return {};
	}
}

/** Encaminha a requisição autenticada (cookie) para o backend e devolve JSON. */
export async function forwardJson(
	token: string | undefined,
	backendPath: string,
	request: Request,
	forwarder: BackendForwarder,
	extraHeaders: Record<string, string> = {}
): Promise<Response> {
	if (!token) {
		return Response.json({ error: 'não autenticado' }, { status: 401 });
	}

	try {
		const headers = new Headers(extraHeaders);
		const init: RequestInit = { method: request.method };
		if (request.method !== 'GET') {
			headers.set('content-type', 'application/json');
			init.body = await request.text();
		}
		init.headers = headers;

		const response = await forwarder(backendPath, token, init);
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
