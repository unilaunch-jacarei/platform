import type { RequestHandler } from './$types';
import { clearSession } from '#lib/server/session.ts';

export const POST: RequestHandler = async ({ cookies }) => {
	await clearSession(cookies);
	return Response.json({ ok: true });
};
