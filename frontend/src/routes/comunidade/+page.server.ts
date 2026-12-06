import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { fetchFeed } from '#lib/server/feed.ts';
import { parsePostType } from '#lib/social.ts';

function requireToken(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

export const load: PageServerLoad = async ({ url, locals }) => {
	const auth = requireToken(locals.token);
	const activePostType = parsePostType(url.searchParams.get('post_type'));
	const page = await fetchFeed(auth, { postType: activePostType });

	return {
		page,
		activePostType,
		unavailable: page === null
	};
};

export const actions: Actions = {
	more: async ({ request, locals }) => {
		const auth = requireToken(locals.token);
		const form = await request.formData();
		const cursor = String(form.get('cursor') ?? '').trim();
		const postType = parsePostType(form.get('post_type'));

		if (!cursor) {
			return fail(400, { error: 'Não foi possível carregar mais publicações.' });
		}

		const page = await fetchFeed(auth, { cursor, postType });
		if (!page) {
			return fail(503, { error: 'Não foi possível carregar mais publicações. Tente novamente.' });
		}

		return {
			moreItems: page.items,
			nextCursor: page.next_cursor,
			hasMore: page.has_more
		};
	}
};
