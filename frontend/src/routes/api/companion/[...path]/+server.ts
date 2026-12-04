import { INTERNAL_SECRET } from '$app/env/private';
import { json } from '@sveltejs/kit';
import { backendFetch } from '#lib/server/backend.ts';
import { createClientIpHeaders } from '#lib/server/client-ip.ts';
import {
	buildCompanionBackendPath,
	extractBearerToken,
	forwardCompanionHeaders,
	isCompanionBodySizeAllowed,
	isCompanionBodyWithinLimit,
	isCompanionMethodAllowed
} from '#lib/server/companion-proxy.ts';
import type { RequestHandler } from './$types';

function clientIpHeaders(ip: string): Record<string, string> {
	try {
		return INTERNAL_SECRET ? createClientIpHeaders(ip, INTERNAL_SECRET) : {};
	} catch {
		return {};
	}
}

const handler: RequestHandler = async ({ request, params, url, getClientAddress }) => {
	const token = extractBearerToken(request.headers.get('authorization'));
	if (!token) {
		return json({ error: 'não autenticado' }, { status: 401, headers: { 'cache-control': 'no-store' } });
	}

	const backendPath = buildCompanionBackendPath(params.path);
	if (!backendPath) {
		return json({ error: 'rota do companion inválida' }, { status: 404 });
	}

	if (!isCompanionMethodAllowed(request.method)) {
		return json({ error: 'método não permitido' }, { status: 405 });
	}

	if (!isCompanionBodyWithinLimit(request.headers.get('content-length'))) {
		return json({ error: 'requisição acima do limite' }, { status: 413 });
	}

	let body: ArrayBuffer | undefined;
	if (request.method !== 'GET') {
		body = await request.arrayBuffer();
		if (!isCompanionBodySizeAllowed(body.byteLength)) {
			return json({ error: 'requisição acima do limite' }, { status: 413 });
		}
	}

	const headers = forwardCompanionHeaders(request.headers, token);
	for (const [name, value] of Object.entries(clientIpHeaders(getClientAddress()))) {
		headers.set(name, value);
	}

	try {
		const response = await backendFetch(`${backendPath}${url.search}`, {
			method: request.method,
			headers,
			body,
			signal: AbortSignal.timeout(30_000)
		});
		const payload = await response.arrayBuffer();
		return new Response(payload, {
			status: response.status,
			headers: {
				'content-type': response.headers.get('content-type') ?? 'application/json',
				'cache-control': 'no-store',
				'x-content-type-options': 'nosniff'
			}
		});
	} catch {
		return json(
			{ error: 'serviço indisponível no momento' },
			{ status: 502, headers: { 'cache-control': 'no-store' } }
		);
	}
};

export const GET = handler;
export const POST = handler;
