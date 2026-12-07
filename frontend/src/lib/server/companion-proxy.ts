const UUID_PATTERN =
	/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const MAX_COMPANION_BODY_BYTES = 12 * 1024 * 1024;

const ALLOWED_PATHS = [
	/^me$/,
	/^projects$/,
	/^tasks$/,
	/^sessions$/,
	/^sessions\/active$/,
	/^sessions\/[0-9a-f-]{36}$/,
	/^sessions\/[0-9a-f-]{36}\/(?:heartbeat|stop|screenshots)$/
];

const ALLOWED_METHODS = new Set(['GET', 'POST']);
const FORWARDED_HEADERS = [
	'accept',
	'accept-language',
	'content-type',
	'x-request-id'
];

/**
 * Mapeia apenas rotas conhecidas do companion para o recurso interno do backend.
 * Isso impede que o token nativo vire um proxy genérico para toda a API.
 */
export function buildCompanionBackendPath(path: string | undefined): string | null {
	if (!path || path.length > 200) return null;
	if (path === 'badges/progress') return '/api/v1/badges/me/progresso';
	if (!ALLOWED_PATHS.some((pattern) => pattern.test(path))) return null;
	return `/api/v1/companion/${path}`;
}

export function isCompanionMethodAllowed(method: string): boolean {
	return ALLOWED_METHODS.has(method.toUpperCase());
}

export function extractBearerToken(authorization: string | null): string | null {
	if (!authorization) return null;
	const [scheme, token, ...rest] = authorization.trim().split(/\s+/);
	if (scheme?.toLowerCase() !== 'bearer' || !token || rest.length > 0) return null;
	if (token.length < 20 || token.length > 4096) return null;
	return token;
}

export function forwardCompanionHeaders(headers: Headers, token: string): Headers {
	const forwarded = new Headers();
	for (const name of FORWARDED_HEADERS) {
		const value = headers.get(name);
		if (value) forwarded.set(name, value);
	}
	forwarded.set('authorization', `Bearer ${token}`);
	forwarded.set('x-request-id', headers.get('x-request-id') ?? crypto.randomUUID());
	return forwarded;
}

export function isCompanionBodyWithinLimit(contentLength: string | null): boolean {
	if (!contentLength) return true;
	const parsed = Number(contentLength);
	return Number.isFinite(parsed) && parsed >= 0 && parsed <= MAX_COMPANION_BODY_BYTES;
}

export function isCompanionBodySizeAllowed(size: number): boolean {
	return size <= MAX_COMPANION_BODY_BYTES;
}

export { MAX_COMPANION_BODY_BYTES, UUID_PATTERN };
