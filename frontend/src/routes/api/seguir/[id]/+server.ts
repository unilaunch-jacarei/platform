import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { UUID_PATTERN } from '#lib/server/errors.ts';

/**
 * BFF das Conexões (seguir/deixar de seguir), ADR 0002 item 5: vínculo
 * assimétrico, sem aprovação e sem botão de aceitar.
 *
 * - `POST /api/seguir/{id}`  → `POST /api/v1/usuarios/{id}/seguir` (idempotente)
 * - `DELETE /api/seguir/{id}` → `DELETE /api/v1/usuarios/{id}/seguir` (idempotente)
 *
 * O token nunca vai ao browser: a UI chama esta rota a partir de uma form
 * action do servidor (Time do Projeto) e o resumo vem do load de cada rota.
 */
export const POST: RequestHandler = async ({ params, locals }) => {
	return repassarSeguir(params.id, locals, 'POST');
};

export const DELETE: RequestHandler = async ({ params, locals }) => {
	return repassarSeguir(params.id, locals, 'DELETE');
};

async function repassarSeguir(
	id: string,
	locals: App.Locals,
	method: 'POST' | 'DELETE'
): Promise<Response> {
	if (!locals.token) {
		return json({ error: 'Sessão expirada' }, { status: 401 });
	}
	if (!UUID_PATTERN.test(id)) {
		return json({ error: 'Participante inválido' }, { status: 400 });
	}
	if (id === locals.user?.id) {
		return json({ error: 'Você não pode seguir a si mesmo' }, { status: 422 });
	}

	try {
		const response = await backendFetch(
			`/api/v1/usuarios/${encodeURIComponent(id)}/seguir`,
			locals.token,
			{ method }
		);
		if (method === 'DELETE') {
			if (!response.ok && response.status !== 404) {
				return json(
					{ error: 'Não foi possível deixar de seguir agora' },
					{ status: response.status }
				);
			}
			return json({ seguindo: false });
		}
		if (!response.ok) {
			return json(
				{ error: 'Não foi possível seguir agora' },
				{ status: response.status }
			);
		}
		return json({ seguindo: true });
	} catch {
		return json({ error: 'Serviço indisponível no momento' }, { status: 503 });
	}
}
