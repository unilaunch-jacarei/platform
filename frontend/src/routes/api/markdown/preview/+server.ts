import type { RequestHandler } from './$types';
import { INTERNAL_SECRET } from '$app/env/private';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { forwardJson } from '#lib/server/social-proxy.ts';

export const POST: RequestHandler = async ({ locals, request, getClientAddress }) =>
	forwardJson(
		locals.token,
		'/api/v1/markdown/preview',
		request,
		backendFetch,
		clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
	);
