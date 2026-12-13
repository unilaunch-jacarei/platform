import { expect, test } from 'bun:test';
import { asCount, asDate, asRecord, asText, validationMessage } from './json.ts';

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

test('asText devolve texto preenchido e recusa vazio ou de outro tipo', () => {
	expect(asText('texto')).toBe('texto');
	expect(asText('  Ana  ')).toBe('  Ana  ');
	expect(asText('   ')).toBeNull();
	expect(asText('')).toBeNull();
	expect(asText(42)).toBeNull();
	expect(asText(null)).toBeNull();
});

test('asDate aceita instante válido e recusa data inválida', () => {
	expect(asDate('2026-12-13T10:00:00')).toBe('2026-12-13T10:00:00');
	expect(asDate('2026-12-13')).toBe('2026-12-13');
	expect(asDate('não é data')).toBeNull();
	expect(asDate('')).toBeNull();
	expect(asDate(42)).toBeNull();
});

test('validationMessage lê error, detail e a lista de validação', () => {
	expect(validationMessage({ error: 'Falhou', detail: 'Detalhe' })).toBe('Falhou');
	expect(validationMessage({ detail: 'Detalhe' })).toBe('Detalhe');
	expect(
		validationMessage({
			detail: [
				{ msg: 'Value error, O título não pode ser removido.' },
				{ msg: 'O comentário pode ter no máximo 5.000 caracteres.' }
			]
		})
	).toBe('O título não pode ser removido. O comentário pode ter no máximo 5.000 caracteres.');
	expect(validationMessage({ detail: [{ sem: 'msg' }] })).toBeNull();
	expect(validationMessage({})).toBeNull();
	expect(validationMessage(null)).toBeNull();
});
