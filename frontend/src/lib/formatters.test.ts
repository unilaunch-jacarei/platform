import { describe, expect, test } from 'bun:test';
import {
	formatCurrencyBRL,
	formatDate,
	formatDateTime,
	formatDuration,
	formatNumber,
	formatRelativeTime,
	formatTime
} from './formatters';

describe('formatters', () => {
	test('formatCurrencyBRL formata valores em reais via Intl.NumberFormat', () => {
		const normalize = (s: string) => s.replace(/\u00a0/g, ' ');
		expect(normalize(formatCurrencyBRL(0))).toBe('R$ 0,00');
		expect(normalize(formatCurrencyBRL(1250.5))).toBe('R$ 1.250,50');
		expect(normalize(formatCurrencyBRL(45))).toBe('R$ 45,00');
		expect(formatCurrencyBRL(null)).toBe('—');
		expect(formatCurrencyBRL(undefined)).toBe('—');
		expect(formatCurrencyBRL(Number.NaN)).toBe('—');
	});

	test('formatNumber formata números em pt-BR', () => {
		expect(formatNumber(12345)).toBe('12.345');
		expect(formatNumber(12.5, { minimumFractionDigits: 1, maximumFractionDigits: 1 })).toBe('12,5');
	});

	test('formatDate formata datas válidas e lida com entradas inválidas', () => {
		const formatted = formatDate('2026-04-15T14:30:00Z', { timeZone: 'UTC' });
		expect(formatted).toContain('15');
		expect(formatted).toContain('04');
		expect(formatted).toContain('2026');
		expect(formatDate(null)).toBe('—');
		expect(formatDate('')).toBe('—');
		expect(formatDate('data-invalida')).toBe('—');
	});

	test('formatDateTime inclui data e hora', () => {
		const formatted = formatDateTime('2026-04-15T14:30:00Z', { timeZone: 'UTC' });
		expect(formatted).toContain('15');
		expect(formatted).toContain('14:30');
		expect(formatDateTime(undefined)).toBe('—');
	});

	test('formatTime formata apenas hora e minuto', () => {
		expect(formatTime('2026-04-15T09:05:00Z', { timeZone: 'UTC' })).toBe('09:05');
		expect(formatTime('invalido')).toBe('—');
	});

	test('formatRelativeTime usa Intl.RelativeTimeFormat com now explícito', () => {
		const now = new Date('2026-04-15T12:00:00Z');
		expect(formatRelativeTime('2026-04-15T11:59:45Z', now)).toBe('agora');
		expect(formatRelativeTime('2026-04-15T11:55:00Z', now)).toBe('há 5 minutos');
		expect(formatRelativeTime('2026-04-15T10:00:00Z', now)).toBe('há 2 horas');
		expect(formatRelativeTime('2026-04-14T12:00:00Z', now)).toBe('ontem');
		expect(formatRelativeTime('2026-04-12T12:00:00Z', now)).toBe('há 3 dias');
		expect(formatRelativeTime('invalido', now)).toBe('—');
	});

	test('formatDuration formata segundos em string compacta', () => {
		expect(formatDuration(0)).toBe('0s');
		expect(formatDuration(45)).toBe('45s');
		expect(formatDuration(120)).toBe('2min');
		expect(formatDuration(3600)).toBe('1h');
		expect(formatDuration(5100)).toBe('1h 25min');
		expect(formatDuration(-10)).toBe('0s');
	});
});
