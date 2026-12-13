import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { parseBoard } from '#lib/boards.ts';
import { parseHourTotals, type HourTotal } from '#lib/hours.ts';
import { backendFetch } from '#lib/server/backend.ts';

function requireToken(token: string | undefined): string {
	if (!token) redirect(303, '/login');
	return token;
}

export const load: PageServerLoad = async ({ locals }) => {
	const token = requireToken(locals.token);
	const userId = locals.user?.id ?? null;

	try {
		const [boardsResponse, hoursResponse] = await Promise.all([
			backendFetch('/api/v1/boards', token),
			backendFetch('/api/v1/companion/hours', token).catch(() => null)
		]);

		if (!boardsResponse.ok) {
			return { boards: [], hourTotals: [] as HourTotal[], unavailable: true, userId };
		}

		const payload: unknown = await boardsResponse.json().catch(() => []);
		const boards = Array.isArray(payload)
			? payload.flatMap((item) => {
					const board = parseBoard(item);
					return board ? [board] : [];
				})
			: [];

		let hourTotals: HourTotal[] = [];
		if (hoursResponse?.ok) {
			hourTotals = parseHourTotals(await hoursResponse.json().catch(() => null));
		}

		return { boards, hourTotals, unavailable: false, userId };
	} catch {
		return { boards: [], hourTotals: [] as HourTotal[], unavailable: true, userId };
	}
};
