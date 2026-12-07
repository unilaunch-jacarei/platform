import { createHmac } from 'node:crypto';

export function createClientIpHeaders(clientIp: string, secret: string): Record<string, string> {
	if (!secret) throw new Error('INTERNAL_SECRET is required');

	return {
		'X-Client-IP': clientIp,
		'X-Client-IP-Signature': createHmac('sha256', secret).update(clientIp).digest('hex')
	};
}

/** Encaminha o IP quando o segredo interno está configurado. */
export function clientIpHeaders(
	clientIp: string,
	secret: string | undefined
): Record<string, string> {
	return secret ? createClientIpHeaders(clientIp, secret) : {};
}
