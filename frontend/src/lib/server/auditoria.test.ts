import { describe, expect, test } from 'bun:test';
import { isModerador, resolveAuditoriaBoard, type AuditoriaBoardOption } from './auditoria';

describe('isModerador', () => {
	test('só o Moderador (is_superuser) acessa a Auditoria', () => {
		expect(isModerador({ is_superuser: true })).toBe(true);
		expect(isModerador({ is_superuser: false })).toBe(false);
		expect(isModerador({})).toBe(false);
		expect(isModerador(null)).toBe(false);
		expect(isModerador(undefined)).toBe(false);
	});
});

describe('resolveAuditoriaBoard', () => {
	const boards: AuditoriaBoardOption[] = [
		{ id: 'b1', title: 'Produto X' },
		{ id: 'b2', title: 'Produto Y' }
	];

	test('usa o Projeto pedido via ?board= quando acessível', () => {
		expect(resolveAuditoriaBoard(boards, 'b2')).toEqual(boards[1]);
	});

	test('cai no primeiro Projeto quando ?board= não é acessível', () => {
		expect(resolveAuditoriaBoard(boards, 'inexistente')).toEqual(boards[0]);
		expect(resolveAuditoriaBoard(boards, null)).toEqual(boards[0]);
	});

	test('sem Projetos devolve null', () => {
		expect(resolveAuditoriaBoard([], 'b1')).toBeNull();
	});
});
