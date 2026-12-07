import { fail, redirect } from '@sveltejs/kit';
import { INTERNAL_SECRET } from '$app/env/private';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { fetchFeed, fetchProjects } from '#lib/server/feed.ts';
import { parsePostType, postContentError } from '#lib/social.ts';

function requireToken(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

async function message(response: Response, fallback: string): Promise<string> {
	try {
		const body = (await response.json()) as { detail?: unknown; error?: unknown };
		if (typeof body.error === 'string') return body.error;
		if (typeof body.detail === 'string') return body.detail;
	} catch {
		/* A resposta pode não conter JSON. */
	}
	return fallback;
}

export const load: PageServerLoad = async ({ url, locals }) => {
	const auth = requireToken(locals.token);
	const activePostType = parsePostType(url.searchParams.get('post_type'));
	const [page, projects] = await Promise.all([
		fetchFeed(auth, { postType: activePostType }),
		fetchProjects(auth, locals.userId ?? locals.user?.id ?? '')
	]);

	return {
		page,
		projects,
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
	},

	create: async ({ request, locals, getClientAddress }) => {
		const auth = requireToken(locals.token);
		const form = await request.formData();
		const content = String(form.get('content') ?? '');
		const projectId = String(form.get('project_id') ?? '').trim();
		const values = { content, project_id: projectId };

		const contentError = postContentError(content);
		if (contentError) {
			return fail(400, { error: contentError, values });
		}

		let project_id: string | null = null;
		if (projectId) {
			const projects = await fetchProjects(auth, locals.userId ?? locals.user?.id ?? '');
			if (!projects.some((project) => project.id === projectId)) {
				return fail(400, { error: 'Selecione um projeto ao qual você tem acesso.', values });
			}
			project_id = projectId;
		}

		try {
			const response = await backendFetch('/api/v1/posts', auth, {
				method: 'POST',
				headers: {
					'content-type': 'application/json',
					...clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
				},
				body: JSON.stringify({ content: content.trim(), project_id })
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await message(response, 'Não foi possível publicar agora. Tente novamente.'),
					values
				});
			}
			return { success: true };
		} catch {
			return fail(503, {
				error: 'Não foi possível publicar agora. Tente novamente.',
				values
			});
		}
	}
};
