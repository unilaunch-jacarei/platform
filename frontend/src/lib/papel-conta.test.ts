import { describe, expect, test } from 'bun:test';
import {
	PAPEIS_CONTA,
	PAPEL_CONTA_PADRAO,
	isPapelConta,
	papelContaDescricao,
	papelContaLabel,
	parsePapelConta
} from './papel-conta';

describe('papel de conta', () => {
	test('expõe os três papéis de conta', () => {
		expect(PAPEIS_CONTA).toEqual(['desenvolvedor', 'cliente', 'gerente']);
	});

	test('o papel padrão do cadastro é desenvolvedor', () => {
		expect(PAPEL_CONTA_PADRAO).toBe('desenvolvedor');
	});

	test.each(['desenvolvedor', 'cliente', 'gerente'])('reconhece %s', (papel) => {
		expect(isPapelConta(papel)).toBe(true);
		expect(parsePapelConta(papel)).toBe(papel);
	});

	test.each([undefined, null, '', 'moderador', 42, {}])(
		'valor inválido %p cai no papel padrão',
		(valor) => {
			expect(isPapelConta(valor)).toBe(false);
			expect(parsePapelConta(valor)).toBe('desenvolvedor');
		}
	);

	test('exibe o rótulo em português do papel de conta', () => {
		expect(papelContaLabel('desenvolvedor')).toBe('Desenvolvedor');
		expect(papelContaLabel('cliente')).toBe('Cliente');
		expect(papelContaLabel('gerente')).toBe('Gerente');
	});

	test('descreve cada papel de conta', () => {
		expect(papelContaDescricao('gerente')).toContain('Projetos');
		expect(papelContaDescricao('cliente')).toContain('Acompanha');
		expect(papelContaDescricao('desenvolvedor')).toContain('Ponto');
	});
});
