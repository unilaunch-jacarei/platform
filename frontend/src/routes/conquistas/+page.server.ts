import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { parseBadgeOverview } from '#lib/badges.ts';
import { backendFetch } from '#lib/server/backend.ts';

function token(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

async function message(response: Response, fallback: string): Promise<string> {
	try {
		const body = await response.json() as { detail?: unknown; error?: unknown };
		if (typeof body.detail === 'string') return body.detail;
		if (typeof body.error === 'string') return body.error;
		if (response.status === 422) return 'Confira o nome, os requisitos e o formato do SVG.';
	} catch {
		return fallback;
	}
	return fallback;
}

export const load: PageServerLoad = async ({ locals }) => {
	const auth = token(locals.token);
	try {
		const response = await backendFetch('/api/v1/badges/me/progresso', auth);
		if (!response.ok) return { overview: null, unavailable: true };
		return { overview: parseBadgeOverview(await response.json()), unavailable: false };
	} catch { return { overview: null, unavailable: true }; }
};

export const actions: Actions = {
	create: async ({ request, locals }) => {
		const auth = token(locals.token);
		const form = await request.formData();
		const name = String(form.get('name') ?? '').trim();
		const grantType = String(form.get('grant_type') ?? 'automatic');
		const criteriaValue = Number(form.get('criteria_value'));
		if (!name) return fail(400, { badgeError: 'Dê um nome para a conquista.' });
		const payload = {
			name,
			description: String(form.get('description') ?? '').trim() || null,
			board_id: String(form.get('board_id') ?? '') || null,
			tier: String(form.get('tier') ?? 'common'),
			relief_svg: String(form.get('relief_svg') ?? '') || null,
			grant_type: grantType,
			criteria_type: grantType === 'automatic' ? 'hours_worked' : null,
			criteria_value: grantType === 'automatic' && Number.isFinite(criteriaValue) ? criteriaValue : null
		};
		try {
			const response = await backendFetch('/api/v1/badges', auth, {
				method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload)
			});
			if (!response.ok) return fail(response.status, {
				badgeError: await message(response, 'Não foi possível salvar a conquista.')
			});
			return { badgeSuccess: 'Conquista criada e adicionada ao catálogo.' };
		} catch { return fail(503, { badgeError: 'O serviço de conquistas está indisponível.' }); }
	},
	evaluate: async ({ locals }) => {
		const auth = token(locals.token);
		try {
			const response = await backendFetch('/api/v1/badges/me/progresso', auth, { method: 'POST' });
			if (!response.ok) return fail(response.status, {
				badgeError: await message(response, 'Não foi possível atualizar seu progresso.')
			});
			return { badgeSuccess: 'Progresso atualizado.' };
		} catch { return fail(503, { badgeError: 'Não foi possível atualizar seu progresso.' }); }
	}
};
