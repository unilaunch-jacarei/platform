import { expect, test } from 'bun:test';
import {
	buildAtivosAgora,
	buildAtivosAgoraFromPresenca,
	NAO_COMPARTILHADA_LABEL,
	parseConexoesResumo,
	splitAtivosAgora
} from './ativos';
import type { PresencaAtivo } from './presenca';

const ANA = { id: '1', email: 'ana@unilaunch.org', nome: 'Ana' };
const BIA = { id: '2', email: 'bia@unilaunch.org', nome: 'Bia' };
const CAIO = { id: '3', email: 'caio@unilaunch.org', nome: 'Caio' };

test('sem presença de terceiros, todos os contatos ficam com estado neutro', () => {
	const ativos = buildAtivosAgora({ seguindo: [ANA], seguidores: [BIA], colegas: [CAIO] });
	expect(ativos).toMatchObject([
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

test('buildAtivosAgoraFromPresenca e splitAtivosAgora separam ativos, sugestões e offline', () => {
	const presencas: PresencaAtivo[] = [
		{
			usuario_id: 'u1',
			nome: 'Ana Silva',
			papel_conta: 'desenvolvedor',
			estado: 'focado',
			ativo: true,
			atividade: 'Trabalhando em Portal ONG',
			projeto_id: 'p1',
			projeto_titulo: 'Portal ONG',
			visto_em: '2026-12-21T19:00:00Z',
			seguindo: true,
			me_segue: true,
			colega: true
		},
		{
			usuario_id: 'u2',
			nome: 'Bruno Dias',
			papel_conta: 'desenvolvedor',
			estado: 'offline',
			ativo: false,
			atividade: null,
			projeto_id: null,
			projeto_titulo: null,
			visto_em: null,
			seguindo: false,
			me_segue: false,
			colega: true
		},
		{
			usuario_id: 'u3',
			nome: 'Clara Mendes',
			papel_conta: 'cliente',
			estado: 'offline',
			ativo: false,
			atividade: null,
			projeto_id: null,
			projeto_titulo: null,
			visto_em: null,
			seguindo: true,
			me_segue: false,
			colega: false
		}
	];

	const lista = buildAtivosAgoraFromPresenca(presencas);
	const { online, offline, sugestoes } = splitAtivosAgora(lista);

	expect(online).toHaveLength(1);
	expect(online[0].state).toBe('focused');
	expect(online[0].activity).toBe('Trabalhando em Portal ONG');
	expect(online[0].projetoTitulo).toBe('Portal ONG');

	expect(sugestoes).toHaveLength(1);
	expect(sugestoes[0].id).toBe('u2');

	expect(offline).toHaveLength(1);
	expect(offline[0].id).toBe('u3');
});
