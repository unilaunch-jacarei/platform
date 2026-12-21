import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseProjetoResumo, type ProjetoResumo } from '#lib/projeto.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export const load: PageServerLoad = async ({ locals, params }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	if (!UUID_PATTERN.test(params.id)) {
		return {
			projeto: null as ProjetoResumo | null,
			unavailable: false,
			notFound: true,
			userId: locals.user.id
		};
	}

	try {
		const response = await backendFetch(`/api/v1/boards/${params.id}`, locals.token);
		if (response.status === 404 || response.status === 403) {
			return {
				projeto: null as ProjetoResumo | null,
				unavailable: false,
				notFound: true,
				userId: locals.user.id
			};
		}
		if (!response.ok) {
			return {
				projeto: null as ProjetoResumo | null,
				unavailable: true,
				notFound: false,
				userId: locals.user.id
			};
		}

		const projeto = parseProjetoResumo(await response.json().catch(() => null));
		return {
			projeto,
			unavailable: !projeto,
			notFound: false,
			userId: locals.user.id
		};
	} catch {
		return {
			projeto: null as ProjetoResumo | null,
			unavailable: true,
			notFound: false,
			userId: locals.user.id
		};
	}
};
