import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parsePresenca } from '#lib/presenca.ts';

/**
 * BFF do estado de Presença do próprio usuário (ADR 0002, item 6): valida o
 * corpo e repassa o PATCH para `PATCH /api/v1/usuarios/me/presenca`. O token
 * nunca vai ao browser — a preferência local vive em localStorage.
 */
export const PATCH: RequestHandler = async ({ locals, request }) => {
	if (!locals.token) return json({ error: 'Sessão expirada' }, { status: 401 });

	let body: unknown = null;
	try {
		body = await request.json();
	} catch {
		return json({ error: 'Corpo inválido' }, { status: 400 });
	}

	const estado = parsePresenca(body);
	if (!estado) return json({ error: 'Estado de Presença inválido' }, { status: 422 });

	try {
		const response = await backendFetch('/api/v1/usuarios/me/presenca', locals.token, {
			method: 'PATCH',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ estado })
		});
		if (!response.ok) {
			return json({ error: 'Não foi possível salvar a Presença' }, { status: response.status });
		}
		const salvo = parsePresenca(await response.json().catch(() => null)) ?? estado;
		return json({ estado: salvo });
	} catch {
		return json({ error: 'Serviço indisponível no momento' }, { status: 503 });
	}
};
