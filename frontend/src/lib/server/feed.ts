import { backendFetch } from '#lib/server/backend.ts';
import { parseFeedPage, type FeedPage, type PostType } from '#lib/social.ts';

export type FeedQuery = {
	cursor?: string | null;
	postType?: PostType | null;
	limit?: number;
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
