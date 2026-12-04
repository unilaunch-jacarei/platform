import { INTERNAL_SECRET } from '$app/env/private';
import { authenticateWithPassword } from '#lib/server/session.ts';
import { createClientIpHeaders } from '#lib/server/client-ip.ts';
import type { RequestHandler } from './$types';

function clientIpHeaders(ip: string): Record<string, string> {
	try {
		return INTERNAL_SECRET ? createClientIpHeaders(ip, INTERNAL_SECRET) : {};
	} catch {
		return {};
	}
}

export const POST: RequestHandler = async ({ request, getClientAddress }) => {
	const contentLength = Number(request.headers.get('content-length') ?? 0);
	if (Number.isFinite(contentLength) && contentLength > 16 * 1024) {
		return Response.json({ error: 'requisição acima do limite' }, { status: 413 });
	}

	const rawBody = await request.text();
	if (rawBody.length > 16 * 1024) {
		return Response.json({ error: 'requisição acima do limite' }, { status: 413 });
	}
	let body: { email?: unknown; password?: unknown } | null = null;
	try {
		body = JSON.parse(rawBody) as { email?: unknown; password?: unknown } | null;
	} catch {
		body = null;
	}

	if (typeof body?.email !== 'string' || typeof body.password !== 'string') {
		return Response.json({ error: 'e-mail e senha são obrigatórios' }, { status: 400 });
	}

	const email = body.email.trim();
	const password = body.password;
	if (!email || email.length > 320 || !password || password.length > 1024) {
		return Response.json({ error: 'e-mail ou senha inválidos' }, { status: 400 });
	}

	try {
		const response = await authenticateWithPassword(
			email,
			password,
			clientIpHeaders(getClientAddress())
		);
		if (response.status === 429) {
			return Response.json(
				{ error: 'Muitas tentativas. Aguarde alguns instantes.' },
				{ status: 429, headers: { 'cache-control': 'no-store' } }
			);
		}
		if (!response.ok) {
			return Response.json(
				{ error: 'e-mail ou senha inválidos' },
				{ status: response.status >= 500 ? 502 : 401, headers: { 'cache-control': 'no-store' } }
			);
		}

		const payload = await response.json().catch(() => null) as { access_token?: unknown; token_type?: unknown } | null;

		if (typeof payload?.access_token !== 'string') {
			return Response.json(
				{ error: 'resposta inválida do serviço de autenticação' },
				{ status: 502 }
			);
		}

		return Response.json(
			{
				access_token: payload.access_token,
				token_type: typeof payload.token_type === 'string' ? payload.token_type : 'bearer'
			},
			{ headers: { 'cache-control': 'no-store' } }
		);
	} catch {
		return Response.json(
			{ error: 'não foi possível conectar ao serviço de autenticação' },
			{ status: 503, headers: { 'cache-control': 'no-store' } }
		);
	}
};
