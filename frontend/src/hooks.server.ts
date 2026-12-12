import { error, redirect } from '@sveltejs/kit';
import type { Handle } from '@sveltejs/kit/hooks';
import { backendFetch } from '#lib/server/backend.ts';
import type { User } from './app';
import { resolveSession } from '#lib/server/resolve-session.ts';
import { temaDoDocumentoDaConta } from '#lib/server/tema.ts';
import { TEMA_PADRAO } from '#lib/preferencias.ts';

export const handle: Handle = async ({ event, resolve }) => {
	const pathname = event.url.pathname;
	const isStaticAsset = pathname.startsWith('/_app/') || pathname === '/favicon.svg' || pathname === '/robots.txt' || pathname === '/service-worker.js' || (/\.(?:css|js|map|png|jpe?g|gif|webp|svg|ico|woff2?)$/i).test(pathname);

	if (isStaticAsset) {
		return resolve(event);
	}

	const sessionToken = event.cookies.get('session_token');
	const isScreenshotContent = pathname.startsWith('/api/screenshots/');
	let sessionUnavailable = false;
	event.locals.user = null;

	if (sessionToken) {
		if (isScreenshotContent) {
			// O backend valida o JWT e a participação no quadro ao servir a imagem.
			// Evita um GET /usuarios/me por imagem e o respectivo rate limit.
			event.locals.token = sessionToken;
		} else {
			const session = await resolveSession<User>(sessionToken, (token) =>
				backendFetch('/api/v1/usuarios/me', token)
			);

			if (session.status === 'authenticated') {
				event.locals.user = session.user;
				event.locals.userId = session.user.id;
				event.locals.token = sessionToken;
			} else if (session.status === 'invalid') {
				event.cookies.delete('session_token', { path: '/' });
			} else {
				sessionUnavailable = true;
			}
		}
	}

	const isApiRoute = pathname.startsWith('/api/');
	const isPublicPage = ['/login', '/cadastro', '/recuperar-senha', '/reset-password', '/playground', '/captura-lead', '/politica-privacidade'].some(
		(path) => pathname === path || pathname.startsWith(`${path}/`)
	);
	if (sessionUnavailable && !isApiRoute && !isPublicPage) {
		throw error(503, 'Não foi possível validar sua sessão. Tente novamente em instantes.');
	}

	if (!event.locals.user && !isApiRoute && !isPublicPage) {
		const next = `${pathname}${event.url.search}`;
		throw redirect(303, `/login?next=${encodeURIComponent(next)}`);
	}

	const tema =
		!isApiRoute && !event.isDataRequest && event.request.method === 'GET' && event.locals.user
			? await temaDoDocumentoDaConta(event.locals.token)
			: TEMA_PADRAO;

	const response = await resolve(event, {
		transformPageChunk: ({ html }) => html.replace('%unilaunch.tema%', tema)
	});

	// Injeção de cabeçalhos de segurança (OWASP Security Headers)
	response.headers.set('X-Frame-Options', 'DENY');
	response.headers.set('X-Content-Type-Options', 'nosniff');
	response.headers.set('Referrer-Policy', 'strict-origin-when-cross-origin');
	response.headers.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
	response.headers.set('Cross-Origin-Opener-Policy', 'same-origin');

	if (!import.meta.env.DEV) {
		response.headers.set('Strict-Transport-Security', 'max-age=31536000; includeSubDomains; preload');
	}

	return response;
};
