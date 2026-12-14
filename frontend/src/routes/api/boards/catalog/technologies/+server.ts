import type { RequestHandler } from './$types';
import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { forwardJson } from '#lib/server/social-proxy.ts';

export const GET: RequestHandler = async ({ url, locals, request, getClientAddress }) => {
	const query = url.searchParams.get('q')?.trim() ?? '';
	if (!query) return Response.json([]);
	const requestedLimit = Number(url.searchParams.get('limit') ?? '10');
	const limit = Number.isFinite(requestedLimit)
		? Math.min(Math.max(Math.trunc(requestedLimit), 1), 20)
		: 10;

	return forwardJson(
		locals.token,
		`/api/v1/boards/catalog/technologies?q=${encodeURIComponent(query)}&limit=${limit}`,
		request,
		backendFetch,
		clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
	);
};
