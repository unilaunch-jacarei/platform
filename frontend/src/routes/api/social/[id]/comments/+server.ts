import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';

/**
 * BFF dos comentários de uma publicação social: repassa o Bearer token do
 * servidor para `GET /api/v1/social/posts/{id}/comments`, sem expor o token ao
 * browser. A resposta crua do backend é interpretada por `parseSocialComments`.
 */
export const GET: RequestHandler = async ({ params, locals }) => {
	if (!locals.token) return json({ error: 'Sessão expirada' }, { status: 401 });
	const postId = params.id?.trim() ?? '';
	if (!UUID_PATTERN.test(postId)) {
		return json({ error: 'Publicação inválida' }, { status: 400 });
	}

	try {
		const response = await backendFetch(
			`/api/v1/social/posts/${encodeURIComponent(postId)}/comments`,
			locals.token
		);
		if (!response.ok) {
			return json(
				{
					error: await backendError(
						response,
						'Não foi possível carregar os comentários.'
					)
				},
				{ status: response.status }
			);
		}
		const payload = await response.json().catch(() => null);
		if (!Array.isArray(payload)) {
			return json({ error: 'Resposta inesperada ao carregar comentários.' }, { status: 502 });
		}
		return json(payload);
	} catch {
		return json(
			{ error: 'Serviço indisponível ao carregar comentários. Tente novamente.' },
			{ status: 503 }
		);
	}
};
