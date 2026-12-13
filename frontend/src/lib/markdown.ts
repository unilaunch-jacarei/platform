import { asRecord } from './json.ts';

/** Lê a prévia devolvida por `POST /api/markdown/preview`. */
export function parseMarkdownPreview(payload: unknown): string | null {
	const body = asRecord(payload);
	if (!body || typeof body.html !== 'string' || !body.html) return null;
	return body.html;
}

export type MarkdownPreviewResult = { ok: true; html: string | null } | { ok: false; error: string };

function message(payload: unknown): string | null {
	const body = asRecord(payload);
	if (!body) return null;
	if (typeof body.error === 'string') return body.error;
	if (typeof body.detail === 'string') return body.detail;
	if (!Array.isArray(body.detail)) return null;

	const messages = body.detail.flatMap((item) => {
		const entry = asRecord(item);
		if (!entry || typeof entry.msg !== 'string') return [];
		return [entry.msg.replace(/^Value error, /, '')];
	});
	return messages.length ? messages.join(' ') : null;
}

/**
 * Pede a prévia ao servidor: a renderização e a sanitização do markdown existem
 * em um único lugar, para a leitura e a escrita não divergirem.
 */
export async function fetchMarkdownPreview(text: string): Promise<MarkdownPreviewResult> {
	try {
		const response = await fetch('/api/markdown/preview', {
			method: 'POST',
			headers: { accept: 'application/json', 'content-type': 'application/json' },
			body: JSON.stringify({ text })
		});
		const payload: unknown = await response.json().catch(() => null);
		if (!response.ok) {
			return {
				ok: false,
				error:
					message(payload) ??
					'Não foi possível gerar a prévia agora. Tente novamente em instantes.'
			};
		}
		return { ok: true, html: parseMarkdownPreview(payload) };
	} catch {
		return {
			ok: false,
			error: 'Não foi possível conectar ao serviço de markdown. Tente novamente.'
		};
	}
}
