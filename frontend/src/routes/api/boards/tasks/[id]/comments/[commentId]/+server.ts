import type { RequestHandler } from './$types';
import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { forwardJson, isUuid } from '#lib/server/social-proxy.ts';

const handler: RequestHandler = async ({ params, locals, request, getClientAddress }) => {
	if (!isUuid(params.id) || !isUuid(params.commentId)) {
		return Response.json({ error: 'comentário inválido' }, { status: 404 });
	}

	return forwardJson(
		locals.token,
		`/api/v1/boards/tasks/${params.id}/comments/${params.commentId}`,
		request,
		backendFetch,
		clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
	);
};

export const PATCH = handler;
export const DELETE = handler;
