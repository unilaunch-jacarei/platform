import { canPublishInProject, parseBoard } from '#lib/boards.ts';
import { backendFetch } from '#lib/server/backend.ts';
import { parseFeedPage, type FeedPage, type PostType } from '#lib/social.ts';

export type FeedQuery = {
	cursor?: string | null;
	postType?: PostType | null;
	limit?: number;
};

export type ProjectOption = {
	id: string;
	title: string;
};

/** Busca uma página da timeline no backend e devolve o contrato já validado. */
export async function fetchFeed(token: string, query: FeedQuery = {}): Promise<FeedPage | null> {
	const params = new URLSearchParams({ limit: String(query.limit ?? 20) });
	if (query.cursor) params.set('cursor', query.cursor);
	if (query.postType) params.set('post_type', query.postType);

	try {
		const response = await backendFetch(`/api/v1/posts?${params.toString()}`, token);
		if (!response.ok) return null;
		return parseFeedPage(await response.json());
	} catch {
		return null;
	}
}

/** Lista os projetos acessíveis ao usuário para o vínculo opcional da publicação. */
export async function fetchProjects(token: string, userId: string): Promise<ProjectOption[]> {
	try {
		const response = await backendFetch('/api/v1/boards', token);
		if (!response.ok) return [];

		const payload: unknown = await response.json();
		if (!Array.isArray(payload)) return [];

		return payload.flatMap((item) => {
			const board = parseBoard(item);
			if (!board || !canPublishInProject(board, userId)) return [];
			return [{ id: board.id, title: board.title }];
		});
	} catch {
		return [];
	}
}
