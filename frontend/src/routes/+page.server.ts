import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseActivityFeed, type ActivityItem } from '#lib/atividade.ts';

export const load: PageServerLoad = async ({ locals }) => {
	if (!locals.token) redirect(303, '/login');

	try {
		const response = await backendFetch('/api/v1/atividade?limit=30', locals.token);
		if (!response.ok) {
			return {
				atividade: [] as ActivityItem[],
				unavailable: true
			};
		}

		const atividade = parseActivityFeed(await response.json().catch(() => null));
		return {
			atividade: atividade ?? [],
			unavailable: false,
			invalid: atividade === null
		};
	} catch {
		return {
			atividade: [] as ActivityItem[],
			unavailable: true
		};
	}
};
