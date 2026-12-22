import { json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';

/**
 * BFF do heartbeat de Presença ao vivo (`POST /api/presenca/ping`):
 * encaminha atividade e Projeto atual (opcionais) para
 * `POST /api/v1/usuarios/me/presenca/ping`. O token nunca vai ao browser.
 */
export const POST: RequestHandler = async ({ locals, request }) => {
	if (!locals.token) return json({ error: 'Sessão expirada' }, { status: 401 });

	let body: unknown = {};
	const text = await request.text();
	if (text.trim()) {
		try {
			body = JSON.parse(text);
		} catch {
			return json({ error: 'Corpo inválido' }, { status: 400 });
		}
	}

	if (!body || typeof body !== 'object' || Array.isArray(body)) {
		return json({ error: 'Corpo inválido' }, { status: 400 });
	}

	const record = body as Record<string, unknown>;
	let atividade: string | null = null;
	if (record.atividade !== undefined && record.atividade !== null) {
		if (typeof record.atividade !== 'string') {
			return json({ error: 'Atividade inválida' }, { status: 422 });
		}
		if (record.atividade.length > 255) {
			return json({ error: 'Atividade excede o limite de 255 caracteres' }, { status: 422 });
		}
		atividade = record.atividade;
	}

	let projeto_id: string | null = null;
	if (record.projeto_id !== undefined && record.projeto_id !== null) {
		if (typeof record.projeto_id !== 'string') {
			return json({ error: 'Projeto inválido' }, { status: 422 });
		}
		projeto_id = record.projeto_id;
	}

	try {
		const response = await backendFetch('/api/v1/usuarios/me/presenca/ping', locals.token, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ atividade, projeto_id })
		});
		if (!response.ok) {
			return json({ error: 'Não foi possível registrar a Presença' }, { status: response.status });
		}
		const payload = await response.json().catch(() => null);
		return json(payload ?? { ok: true });
	} catch {
		return json({ error: 'Serviço indisponível no momento' }, { status: 503 });
	}
};
