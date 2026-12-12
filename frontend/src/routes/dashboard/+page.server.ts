import { redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { parseDashboard } from '#lib/dashboard.ts';
import { backendFetch } from '#lib/server/backend.ts';

function requireToken(token: string | undefined): string {
	if (!token) redirect(303, '/login');
	return token;
}

export const load: PageServerLoad = async ({ locals }) => {
	const token = requireToken(locals.token);

	try {
		const response = await backendFetch('/api/v1/dashboard', token);
		if (!response.ok) return { dashboard: null, unavailable: true };

		const dashboard = parseDashboard(await response.json().catch(() => null));
		return { dashboard, unavailable: dashboard === null };
	} catch {
		return { dashboard: null, unavailable: true };
	}
};

export const actions: Actions = {
	retry: async ({ locals }) => {
		requireToken(locals.token);
		redirect(303, '/dashboard');
	}
};
