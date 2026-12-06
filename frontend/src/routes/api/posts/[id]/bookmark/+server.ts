import type { RequestHandler } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { forwardJson, isUuid } from '#lib/server/social-proxy.ts';

const handler: RequestHandler = async ({ params, locals, request }) => {
	if (!isUuid(params.id)) {
		return Response.json({ error: 'publicação inválida' }, { status: 404 });
	}
	return forwardJson(locals.token, `/api/v1/posts/${params.id}/bookmark`, request, backendFetch);
};

export const POST = handler;
export const DELETE = handler;
