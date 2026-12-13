import { expect, test } from 'bun:test';
import { asCount, asRecord } from './json.ts';

test('asRecord aceita objeto e recusa array, nulo e primitivo', () => {
	expect(asRecord({ id: '1' })).toEqual({ id: '1' });
	expect(asRecord([{ id: '1' }])).toBeNull();
	expect(asRecord(null)).toBeNull();
	expect(asRecord('texto')).toBeNull();
	expect(asRecord(42)).toBeNull();
});

test('asCount normaliza contagens inválidas para zero', () => {
	expect(asCount(3)).toBe(3);
	expect(asCount(2.9)).toBe(2);
	expect(asCount(-1)).toBe(0);
	expect(asCount(Number.NaN)).toBe(0);
	expect(asCount('3')).toBe(0);
	expect(asCount(null)).toBe(0);
});
