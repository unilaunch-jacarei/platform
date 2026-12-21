import { describe, expect, test } from 'bun:test';
import { conexaoBotaoLabel, parseConexaoEstado, parseConexoes } from './conexoes';

const ANA = { id: 'ana', email: 'ana@unilaunch.org', nome: 'Ana' };
const BIA = { id: 'bia', email: 'bia@unilaunch.org', nome: null };

describe('conexoes', () => {
	test('lê seguindo, seguidores e colegas do resumo', () => {
		const resumo = parseConexoes({
			seguindo: [BIA],
			seguidores: [ANA],
			colegas: [{ id: 'caio', email: 'caio@unilaunch.org', nome: 'Caio' }]
		});

		expect(resumo).not.toBeNull();
		expect(resumo?.seguindo.map((u) => u.id)).toEqual(['bia']);
		expect(resumo?.seguidores.map((u) => u.id)).toEqual(['ana']);
		expect(resumo?.colegas.map((u) => u.id)).toEqual(['caio']);
		expect(resumo?.seguindo[0].nome).toBeNull();
	});

	test('descarta payloads inválidos', () => {
		expect(parseConexoes(null)).toBeNull();
		expect(parseConexoes({ seguindo: [] })).toBeNull();
		expect(
			parseConexoes({ seguindo: [{ id: 'sem-email' }], seguidores: [], colegas: [] })
		).toEqual({ seguindo: [], seguidores: [], colegas: [] });
	});

	test('lê o estado de vínculo com um participante', () => {
		const estado = parseConexaoEstado({
			usuario: BIA,
			seguindo: true,
			me_segue: false,
			colegas: true
		});

		expect(estado).toEqual({
			id: 'bia',
			email: 'bia@unilaunch.org',
			nome: null,
			seguindo: true,
			me_segue: false,
			colegas: true
		});
	});

	test('estado ausente de flags assume falso', () => {
		const estado = parseConexaoEstado({ usuario: ANA });
		expect(estado?.seguindo).toBe(false);
		expect(estado?.me_segue).toBe(false);
		expect(estado?.colegas).toBe(false);
	});

	test('descarta estado sem usuário', () => {
		expect(parseConexaoEstado({ seguindo: true })).toBeNull();
	});

	test('o rótulo do botão alterna seguir/deixar de seguir', () => {
		expect(conexaoBotaoLabel(false)).toBe('Seguir');
		expect(conexaoBotaoLabel(true)).toBe('Deixar de seguir');
	});
});
