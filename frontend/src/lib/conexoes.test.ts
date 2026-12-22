import { describe, expect, test } from 'bun:test';
import {
	buildConexoesSeccoes,
	conexaoBotaoLabel,
	conexaoEstadoDoResumo,
	parseConexaoEstado,
	parseConexoes
} from './conexoes';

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

describe('seções de Conexões (Currículo Vivo e Time do Projeto)', () => {
	const CAIO = { id: 'caio', email: 'caio@unilaunch.org', nome: 'Caio' };

	test('monta seguindo, seguidores e colegas com o estado de seguir de cada um', () => {
		const secoes = buildConexoesSeccoes({
			seguindo: [BIA],
			seguidores: [ANA, CAIO],
			colegas: [BIA, CAIO]
		});

		expect(secoes.map((secao) => secao.key)).toEqual(['seguindo', 'seguidores', 'colegas']);
		expect(secoes[0].label).toBe('Seguindo');
		expect(secoes[0].usuarios).toEqual([
			{ id: 'bia', label: 'bia@unilaunch.org', seguindo: true, meSegue: false, colega: true }
		]);
		expect(secoes[1].usuarios).toEqual([
			{ id: 'ana', label: 'Ana', seguindo: false, meSegue: true, colega: false },
			{ id: 'caio', label: 'Caio', seguindo: false, meSegue: true, colega: true }
		]);
		expect(secoes[2].usuarios.map((u) => [u.id, u.seguindo])).toEqual([
			['bia', true],
			['caio', false]
		]);
	});

	test('seguindo vence o e-mail como rótulo, e sem nome usa o e-mail', () => {
		const secoes = buildConexoesSeccoes({ seguindo: [BIA, ANA], seguidores: [], colegas: [] });
		expect(secoes[0].usuarios.map((u) => u.label)).toEqual([
			'bia@unilaunch.org',
			'Ana'
		]);
	});

	test('o estado de vínculo de um Membro do Projeto vem do resumo de Conexões', () => {
		const resumo = { seguindo: [BIA], seguidores: [ANA], colegas: [ANA, BIA] };
		expect(conexaoEstadoDoResumo(resumo, 'ana')).toEqual({
			seguindo: false,
			meSegue: true,
			colega: true
		});
		expect(conexaoEstadoDoResumo(resumo, 'bia')).toEqual({
			seguindo: true,
			meSegue: false,
			colega: true
		});
		expect(conexaoEstadoDoResumo(resumo, 'desconhecido')).toEqual({
			seguindo: false,
			meSegue: false,
			colega: false
		});
	});
});
