import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { TAMANHOS_IMAGEM } from '#lib/perfil.ts';
import type { RequestHandler } from './$types';

const CACHE_LONGO = 'private, max-age=31536000, immutable';

export const GET: RequestHandler = async ({ params, locals, request, url, getClientAddress }) => {
	if (!locals.token) {
		return Response.json({ error: 'não autenticado' }, { status: 401 });
	}
	const tamanho = Number(params.tamanho);
	if (!(TAMANHOS_IMAGEM as readonly number[]).includes(tamanho)) {
		return Response.json({ error: 'tamanho de imagem inválido' }, { status: 404 });
	}
	const versao = url.searchParams.get('v')?.trim() ?? '';
	if (!versao) {
		return Response.json({ error: 'versão de imagem ausente' }, { status: 404 });
	}

	const condicional = request.headers.get('if-none-match');
	const headers: Record<string, string> = clientIpHeaders(getClientAddress(), INTERNAL_SECRET);
	if (condicional) headers['if-none-match'] = condicional;

	try {
		const response = await backendFetch(
			`/api/v1/usuarios/imagem/${encodeURIComponent(versao)}/${tamanho}`,
			locals.token,
			{ headers }
		);
		const etag = response.headers.get('etag');
		if (response.status === 304) {
			return new Response(null, {
				status: 304,
				headers: { ...(etag ? { etag } : {}), 'cache-control': CACHE_LONGO }
			});
		}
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
				'content-type': response.headers.get('content-type') ?? 'image/webp',
				'cache-control': response.headers.get('cache-control') ?? CACHE_LONGO,
				...(etag ? { etag } : {}),
				'x-content-type-options': 'nosniff'
			}
		});
	} catch {
		return Response.json({ error: 'serviço indisponível no momento' }, { status: 503 });
	}
};
