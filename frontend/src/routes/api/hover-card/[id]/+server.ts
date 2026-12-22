import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { UUID_PATTERN } from '#lib/server/errors.ts';

/**
 * BFF do Card de Perfil flutuante. O token JWT nunca vai ao browser; o
 * componente `ProfileHoverCard` consulta esta rota sob demanda (hover/foco).
 */
export const GET: RequestHandler = async ({ params, locals }) => {
	if (!locals.token) {
		return json({ error: 'não autenticado' }, { status: 401 });
	}
	if (!UUID_PATTERN.test(params.id)) {
		return json({ error: 'Participante inválido' }, { status: 400 });
	}

	try {
		const response = await backendFetch(
			`/api/v1/usuarios/${encodeURIComponent(params.id)}/hover-card`,
			locals.token
		);
		const body = await response.json().catch(() => null);
		if (!response.ok) {
			return json(
				body ?? { error: 'Não foi possível carregar o Card de Perfil' },
				{ status: response.status }
			);
		}
		return json(body, { status: response.status });
	} catch {
		return json({ error: 'Serviço indisponível no momento' }, { status: 503 });
	}
};
