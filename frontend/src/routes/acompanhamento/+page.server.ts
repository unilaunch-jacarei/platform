import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseBoardScreenshots, type BoardScreenshots } from '#lib/screenshots.ts';

type BoardOption = {
	id: string;
	title: string;
	description: string | null;
};

function parseBoards(payload: unknown): BoardOption[] {
	if (!Array.isArray(payload)) return [];
	return payload.flatMap((item) => {
		if (!item || typeof item !== 'object') return [];
		const board = item as Record<string, unknown>;
		if (typeof board.id !== 'string' || typeof board.title !== 'string') return [];
		return [
			{
				id: board.id,
				title: board.title,
				description: typeof board.description === 'string' ? board.description : null
			}
		];
	});
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token) redirect(303, '/login');

	try {
		const boardsResponse = await backendFetch('/api/v1/boards', locals.token);
		if (!boardsResponse.ok) {
			return {
				boards: [] as BoardOption[],
				selectedBoardId: null,
				screenshots: null as BoardScreenshots | null,
				unavailable: true
			};
		}

		const boards = parseBoards(await boardsResponse.json().catch(() => []));
		const requested = url.searchParams.get('board');
		const selected = boards.find((board) => board.id === requested) ?? boards[0] ?? null;
		if (!selected) {
			return { boards, selectedBoardId: null, screenshots: null, unavailable: false };
		}

		const screenshotsResponse = await backendFetch(
			`/api/v1/boards/${selected.id}/screenshots`,
			locals.token
		);
		if (!screenshotsResponse.ok) {
			return {
				boards,
				selectedBoardId: selected.id,
				screenshots: null as BoardScreenshots | null,
				unavailable: false,
				error:
					screenshotsResponse.status === 403
						? 'Você não possui acesso às capturas deste projeto.'
						: 'Não foi possível carregar as capturas agora.'
			};
		}

		const screenshots = parseBoardScreenshots(
			await screenshotsResponse.json().catch(() => null)
		);
		return {
			boards,
			selectedBoardId: selected.id,
			screenshots,
			unavailable: false,
			error: screenshots ? null : 'A resposta de capturas veio em um formato inválido.'
		};
	} catch {
		return {
			boards: [] as BoardOption[],
			selectedBoardId: null,
			screenshots: null as BoardScreenshots | null,
			unavailable: true
		};
	}
};
