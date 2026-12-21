import { INTERNAL_SECRET } from '$app/env/private';
import { json } from '@sveltejs/kit';
import { backendFetch } from '#lib/server/backend.ts';
import { createClientIpHeaders } from '#lib/server/client-ip.ts';
import { isModerador } from '#lib/server/auditoria.ts';
import { UUID_PATTERN } from '#lib/server/errors.ts';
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
		return json({ error: 'não autenticado' }, { status: 401 });
	}
	// Evidências só existem para Auditoria: o BFF valida o Moderador antes de
	// chamar o backend (ADR 0002, item 7). Membro do Projeto e Cliente: 403.
	if (!isModerador(locals.user)) {
		return json({ error: 'Acesso restrito ao Moderador' }, { status: 403 });
	}
	if (!UUID_PATTERN.test(params.id)) {
		return json({ error: 'captura inválida' }, { status: 404 });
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
		return json({ error: 'serviço indisponível no momento' }, { status: 503 });
	}
};
