/**
 * Formatadores baseados em `Intl.*` (pt-BR) para moeda, números, datas,
 * horários, tempo relativo e durações.
 *
 * Para evitar hydration mismatch em tempo relativo, prefira passar `now`
 * explicitamente ou renderizar após a montagem no cliente.
 */

const LOCALE = 'pt-BR';

const currencyBRL = new Intl.NumberFormat(LOCALE, {
	style: 'currency',
	currency: 'BRL'
});

const defaultDateFormatter = new Intl.DateTimeFormat(LOCALE, {
	day: '2-digit',
	month: '2-digit',
	year: 'numeric'
});

const defaultDateTimeFormatter = new Intl.DateTimeFormat(LOCALE, {
	day: '2-digit',
	month: '2-digit',
	year: 'numeric',
	hour: '2-digit',
	minute: '2-digit'
});

const defaultTimeFormatter = new Intl.DateTimeFormat(LOCALE, {
	hour: '2-digit',
	minute: '2-digit'
});

const relativeFormatter = new Intl.RelativeTimeFormat(LOCALE, {
	numeric: 'auto'
});

type DateInput = string | number | Date | null | undefined;

function toValidDate(value: DateInput): Date | null {
	if (value === null || value === undefined || value === '') return null;
	const date = value instanceof Date ? value : new Date(value);
	return Number.isNaN(date.getTime()) ? null : date;
}

/** Formata valor numérico em reais (BRL), ou `—` para nulo/inválido. */
export function formatCurrencyBRL(value: number | null | undefined): string {
	if (value === null || value === undefined || !Number.isFinite(value)) return '—';
	return currencyBRL.format(value);
}

/** Formata número em pt-BR via `Intl.NumberFormat`. */
export function formatNumber(value: number, options?: Intl.NumberFormatOptions): string {
	if (!Number.isFinite(value)) return '—';
	return new Intl.NumberFormat(LOCALE, options).format(value);
}

/** Formata data (dd/mm/aaaa por padrão) via `Intl.DateTimeFormat`. */
export function formatDate(value: DateInput, options?: Intl.DateTimeFormatOptions): string {
	const date = toValidDate(value);
	if (!date) return '—';
	if (!options) return defaultDateFormatter.format(date);
	return new Intl.DateTimeFormat(LOCALE, {
		day: '2-digit',
		month: '2-digit',
		year: 'numeric',
		...options
	}).format(date);
}

/** Formata data e hora via `Intl.DateTimeFormat`. */
export function formatDateTime(value: DateInput, options?: Intl.DateTimeFormatOptions): string {
	const date = toValidDate(value);
	if (!date) return '—';
	if (!options) return defaultDateTimeFormatter.format(date);
	return new Intl.DateTimeFormat(LOCALE, {
		day: '2-digit',
		month: '2-digit',
		year: 'numeric',
		hour: '2-digit',
		minute: '2-digit',
		...options
	}).format(date);
}

/** Formata apenas hora e minuto (HH:mm) via `Intl.DateTimeFormat`. */
export function formatTime(value: DateInput, options?: Intl.DateTimeFormatOptions): string {
	const date = toValidDate(value);
	if (!date) return '—';
	if (!options) return defaultTimeFormatter.format(date);
	return new Intl.DateTimeFormat(LOCALE, {
		hour: '2-digit',
		minute: '2-digit',
		...options
	}).format(date);
}

/**
 * Formata tempo relativo em pt-BR via `Intl.RelativeTimeFormat`.
 * Aceita `now` explícito para testes determinísticos e segurança contra
 * hydration mismatch.
 */
export function formatRelativeTime(value: DateInput, now: number | Date = Date.now()): string {
	const date = toValidDate(value);
	if (!date) return '—';
	const refMs = now instanceof Date ? now.getTime() : now;
	if (!Number.isFinite(refMs)) return '—';

	const diffSeconds = Math.round((date.getTime() - refMs) / 1000);
	const absSeconds = Math.abs(diffSeconds);

	if (absSeconds < 45) return 'agora';
	if (absSeconds < 3600) {
		return relativeFormatter.format(Math.round(diffSeconds / 60), 'minute');
	}
	if (absSeconds < 86400) {
		return relativeFormatter.format(Math.round(diffSeconds / 3600), 'hour');
	}
	if (absSeconds < 604800) {
		return relativeFormatter.format(Math.round(diffSeconds / 86400), 'day');
	}
	if (absSeconds < 2592000) {
		return relativeFormatter.format(Math.round(diffSeconds / 604800), 'week');
	}
	if (absSeconds < 31536000) {
		return relativeFormatter.format(Math.round(diffSeconds / 2592000), 'month');
	}
	return relativeFormatter.format(Math.round(diffSeconds / 31536000), 'year');
}

/** Formata duração em segundos de forma compacta (`1h 25min`, `2min`, `45s`). */
export function formatDuration(totalSeconds: number): string {
	if (!Number.isFinite(totalSeconds) || totalSeconds <= 0) return '0s';
	const seconds = Math.floor(totalSeconds);
	if (seconds < 60) return `${seconds}s`;
	const hours = Math.floor(seconds / 3600);
	const minutes = Math.floor((seconds % 3600) / 60);
	if (hours === 0) return `${minutes}min`;
	if (minutes === 0) return `${hours}h`;
	return `${hours}h ${minutes}min`;
}
