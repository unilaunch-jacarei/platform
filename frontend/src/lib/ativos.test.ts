import { expect, test } from 'bun:test';
import {
	buildAtivosAgora,
	NAO_COMPARTILHADA_LABEL,
	parseConexoesResumo
} from './ativos';

const ANA = { id: '1', email: 'ana@unilaunch.org', nome: 'Ana' };
const BIA = { id: '2', email: 'bia@unilaunch.org', nome: 'Bia' };
const CAIO = { id: '3', email: 'caio@unilaunch.org', nome: 'Caio' };

test('sem presença de terceiros, todos os contatos ficam com estado neutro', () => {
	const ativos = buildAtivosAgora({ seguindo: [ANA], seguidores: [BIA], colegas: [CAIO] });
	expect(ativos).toEqual([
		{ id: '1', label: 'Ana', state: 'offline', statusLabel: NAO_COMPARTILHADA_LABEL },
		{ id: '2', label: 'Bia', state: 'offline', statusLabel: NAO_COMPARTILHADA_LABEL },
		{ id: '3', label: 'Caio', state: 'offline', statusLabel: NAO_COMPARTILHADA_LABEL }
	]);
});

test('não repete contatos que são seguindo e colegas ao mesmo tempo', () => {
	const ativos = buildAtivosAgora({ seguindo: [ANA], seguidores: [], colegas: [ANA] });
	expect(ativos).toHaveLength(1);
	expect(ativos[0].id).toBe('1');
});

test('nenhum estado "online" é inventado', () => {
	const ativos = buildAtivosAgora({ seguindo: [ANA, BIA], seguidores: [], colegas: [CAIO] });
	expect(ativos.every((ativo) => ativo.state === 'offline')).toBe(true);
});

test('usa o e-mail como rótulo quando não há nome', () => {
	const ativos = buildAtivosAgora({
		seguindo: [{ id: '9', email: 'sem-nome@unilaunch.org', nome: null }],
		seguidores: [],
		colegas: []
	});
	expect(ativos[0].label).toBe('sem-nome@unilaunch.org');
});

test('parseConexoesResumo descarta payload inválido', () => {
	expect(parseConexoesResumo({ seguindo: [], seguidores: [], colegas: [] })).toEqual({
		seguindo: [],
		seguidores: [],
		colegas: []
	});
	expect(parseConexoesResumo({ seguindo: [] })).toBeNull();
	expect(parseConexoesResumo(null)).toBeNull();
});
