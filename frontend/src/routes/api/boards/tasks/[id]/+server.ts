import type { RequestHandler } from './$types';
import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { forwardJson, isUuid } from '#lib/server/social-proxy.ts';

export const GET: RequestHandler = async ({ params, locals, request, getClientAddress }) => {
	if (!isUuid(params.id)) {
		return Response.json({ error: 'tarefa inválida' }, { status: 404 });
	}

	return forwardJson(
		locals.token,
		`/api/v1/boards/tasks/${params.id}`,
		request,
		backendFetch,
		clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
	);
};

export const PATCH: RequestHandler = async ({ params, locals, request, getClientAddress }) => {
	if (!isUuid(params.id)) {
		return Response.json({ error: 'tarefa inválida' }, { status: 404 });
	}

	return forwardJson(
		locals.token,
		`/api/v1/boards/tasks/${params.id}`,
		request,
		backendFetch,
		clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
	);
};
