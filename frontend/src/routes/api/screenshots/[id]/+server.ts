import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { createClientIpHeaders } from '#lib/server/client-ip.ts';
import { UUID_PATTERN } from '#lib/server/companion-proxy.ts';
import type { RequestHandler } from './$types';

function clientIpHeaders(ip: string): Record<string, string> {
	try {
		return INTERNAL_SECRET ? createClientIpHeaders(ip, INTERNAL_SECRET) : {};
	} catch {
		return {};
	}
}

export const GET: RequestHandler = async ({ params, locals, getClientAddress }) => {
	if (!locals.token) {
		return Response.json({ error: 'não autenticado' }, { status: 401 });
	}
	if (!UUID_PATTERN.test(params.id)) {
		return Response.json({ error: 'captura inválida' }, { status: 404 });
	}

	try {
		const response = await backendFetch(`/api/v1/screenshots/${params.id}`, locals.token, {
			headers: clientIpHeaders(getClientAddress())
		});
		if (!response.ok) {
			const payload = await response.arrayBuffer();
			return new Response(payload, {
				status: response.status,
				headers: {
					'content-type': response.headers.get('content-type') ?? 'application/json',
					'cache-control': 'no-store',
					'x-content-type-options': 'nosniff'
				}
			});
		}

		return new Response(response.body, {
			status: 200,
			headers: {
				'content-type': response.headers.get('content-type') ?? 'application/octet-stream',
				'content-disposition': response.headers.get('content-disposition') ?? 'inline',
				'cache-control': 'private, no-store',
				'x-content-type-options': 'nosniff'
			}
		});
	} catch {
		return Response.json({ error: 'serviço indisponível no momento' }, { status: 503 });
	}
};
