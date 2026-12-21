import { error, redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { isModerador, resolveAuditoriaBoard, type AuditoriaBoardOption } from '#lib/server/auditoria.ts';
import { parseProjetosOptions } from '#lib/projeto.ts';
import { parseBoardScreenshots, type BoardScreenshots } from '#lib/screenshots.ts';

/**
 * `/auditoria/evidencias` é a consulta excepcional das Evidências pelo
 * Moderador (ADR 0002, item 7). O gate é `is_superuser` no BFF, antes de
 * chamar o endpoint original de capturas; membro/Cliente recebem 403.
 */
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

function emptyData(unavailable: boolean, boardId: string | null = null) {
	return {
		boards: [] as AuditoriaBoardOption[],
		selectedBoardId: boardId,
		evidencias: null as BoardScreenshots | null,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');
	if (!isModerador(locals.user)) {
		throw error(403, 'Acesso restrito ao Moderador.');
	}

	try {
		const boardsResponse = await backendFetch('/api/v1/boards', locals.token);
		if (!boardsResponse.ok) return emptyData(true);

		const boards = parseProjetosOptions(await boardsResponse.json().catch(() => []));
		const requested = url.searchParams.get('board');
		const requestedBoard = requested && UUID_PATTERN.test(requested) ? requested : null;
		const selected = resolveAuditoriaBoard(boards, requestedBoard);
		if (!selected) {
			return { boards, selectedBoardId: null, evidencias: null, unavailable: false };
		}

		const screenshotsResponse = await backendFetch(
			`/api/v1/boards/${encodeURIComponent(selected.id)}/screenshots`,
			locals.token
		).catch(() => null);

		if (screenshotsResponse && !screenshotsResponse.ok) {
			return { boards, selectedBoardId: selected.id, evidencias: null, unavailable: true };
		}

		const evidencias =
			screenshotsResponse?.ok === true
				? parseBoardScreenshots(await screenshotsResponse.json().catch(() => null))
				: null;

		return {
			boards,
			selectedBoardId: selected.id,
			evidencias,
			unavailable: false
		};
	} catch {
		return emptyData(true);
	}
};
