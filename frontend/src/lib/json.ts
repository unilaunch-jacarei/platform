export type BackendRecord = Record<string, unknown>;

export function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' && !Array.isArray(value)
		? (value as BackendRecord)
		: null;
}

export function asCount(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}

/** Texto preenchido; vazio, só espaços ou de outro tipo vira `null`. */
export function asText(value: unknown): string | null {
	return typeof value === 'string' && value.trim() ? value : null;
}

/** Instante ISO válido; vazio ou data inválida vira `null`. */
export function asDate(value: unknown): string | null {
	if (typeof value !== 'string' || !value) return null;
	return Number.isNaN(new Date(value).getTime()) ? null : value;
}

/** Mensagem de validação do backend: `error`, `detail` em texto ou a lista do FastAPI. */
export function validationMessage(payload: unknown): string | null {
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
