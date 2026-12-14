import type { RequestHandler } from './$types';
import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';

export const GET: RequestHandler = async ({ request, getClientAddress }) => {
	try {
		const response = await backendFetch('/api/v1/public/leads/catalog/interest-areas', {
			headers: {
				accept: 'application/json',
				...clientIpHeaders(getClientAddress(), INTERNAL_SECRET),
				'X-Request-ID': request.headers.get('X-Request-ID') ?? crypto.randomUUID()
			}
		});
		const body = await response.json().catch(() => ({ error: 'Resposta inválida do serviço.' }));
		return Response.json(body, {
			status: response.status,
			headers: response.ok ? { 'cache-control': 'public, max-age=300' } : undefined
		});
	} catch {
		return Response.json({ error: 'Serviço indisponível no momento.' }, { status: 503 });
	}
};
