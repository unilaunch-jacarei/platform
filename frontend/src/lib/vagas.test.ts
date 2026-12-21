import { expect, test } from 'bun:test';
import {
	candidaturaForVaga,
	candidatoVagaLabel,
	constraintRotulo,
	formatPagamentoPorHora,
	formatPrazoDias,
	formatQuantidadePessoas,
	parseCandidatosBoard,
	parseMinhasCandidaturas,
	parseVagasBoard,
	parseVitrineVagas
} from './vagas.ts';

const vagaPayload = (overrides: Record<string, unknown> = {}) => ({
	id: 'v1',
	board_id: 'p1',
	titulo: 'Dev Front-end',
	descricao: 'Construir a vitrine',
	quantidade_pessoas: 2,
	pagamento_por_hora: 40,
	desafio: 'Lançar o portal da ONG',
	prazo_dias: 30,
	constraint: {
		id: 'k1',
		vaga_id: 'v1',
		tipo: 'dedicacao_exclusiva_horas_dia',
		descricao: null,
		horas_por_dia: 4,
		horario_inicio: null,
		horario_fim: null,
		dias_semana: null,
		rotulo: 'Dedicação exclusiva de 4 h/dia'
	},
	board: {
		id: 'p1',
		title: 'Projeto Alfa',
		description: 'Site da ONG',
		desafio: null,
		prazo_dias: null,
		estado: 'contratando'
	},
	candidaturas_count: 3,
	created_at: '2026-01-02T10:00:00Z',
	...overrides
});

test('vitrine: interpreta a Vaga completa com Constraint e Projeto', () => {
	const vagas = parseVitrineVagas([vagaPayload()]);
	expect(vagas).toHaveLength(1);
	expect(vagas[0]).toMatchObject({
		id: 'v1',
		boardId: 'p1',
		titulo: 'Dev Front-end',
		quantidadePessoas: 2,
		pagamentoPorHora: 40,
		prazoDias: 30,
		desafio: 'Lançar o portal da ONG',
		candidaturasCount: 3
	});
	expect(vagas[0].constraint?.rotulo).toBe('Dedicação exclusiva de 4 h/dia');
	expect(vagas[0].board?.title).toBe('Projeto Alfa');
	expect(vagas[0].board?.estado).toBe('contratando');
});

test('vitrine: descarta payload inválido e aceita lista vazia', () => {
	expect(parseVitrineVagas(null)).toEqual([]);
	expect(parseVitrineVagas([])).toEqual([]);
	expect(parseVitrineVagas([{ id: 'x' }, null, 'nope', vagaPayload()])).toHaveLength(1);
});

test('Constraint sem rótulo do backend recebe um rótulo legível (mesma regra)', () => {
	expect(
		constraintRotulo({
			tipo: 'dedicacao_exclusiva_horas_dia',
			descricao: null,
			horasPorDia: 3,
			horarioInicio: null,
			horarioFim: null,
			diasSemana: null
		})
	).toBe('Dedicação exclusiva de 3 h/dia');
	expect(
		constraintRotulo({
			tipo: 'horario_fixo',
			descricao: null,
			horasPorDia: null,
			horarioInicio: '14:00',
			horarioFim: '18:00',
			diasSemana: 'seg, ter'
		})
	).toBe('Horário fixo 14:00–18:00 nos dias seg, ter');
	expect(
		constraintRotulo({
			tipo: 'outra',
			descricao: 'Ter disponibilidade aos sábados',
			horasPorDia: null,
			horarioInicio: null,
			horarioFim: null,
			diasSemana: null
		})
	).toBe('Ter disponibilidade aos sábados');
});

test('Vagas do Projeto: lista da Contratação e descarte de inválidos', () => {
	const vagas = parseVagasBoard([vagaPayload({ board: undefined })]);
	expect(vagas).toHaveLength(1);
	expect(vagas[0].board).toBeNull();
	expect(parseVagasBoard({})).toEqual([]);
});

test('minhas Candidaturas: interpreta status e vínculo com a Vaga', () => {
	const candidaturas = parseMinhasCandidaturas([
		{ id: 'c1', vaga_id: 'v1', candidato_id: 'u2', status: 'pendente', mensagem: 'Oi!' },
		{ id: 'c2', vaga_id: 'v2', candidato_id: 'u2', status: 'selecionada' },
		{ id: 'c3', vaga_id: 'v3', status: 'status-inesperado' }
	]);
	expect(candidaturas).toHaveLength(2);
	expect(candidaturas[0]).toMatchObject({ id: 'c1', vagaId: 'v1', status: 'pendente' });
	expect(candidaturas[1].status).toBe('selecionada');
	expect(parseMinhasCandidaturas(null)).toEqual([]);
});

test('estado da própria Candidatura por Vaga: não candidatado, candidatado, selecionado, rejeitado', () => {
	const candidaturas = parseMinhasCandidaturas([
		{ id: 'c1', vaga_id: 'v1', status: 'pendente' },
		{ id: 'c2', vaga_id: 'v2', status: 'selecionada' },
		{ id: 'c3', vaga_id: 'v3', status: 'rejeitada' }
	]);
	expect(candidaturaForVaga(candidaturas, 'v1').state).toBe('candidatado');
	expect(candidaturaForVaga(candidaturas, 'v2').state).toBe('selecionada');
	expect(candidaturaForVaga(candidaturas, 'v3').state).toBe('rejeitada');
	expect(candidaturaForVaga(candidaturas, 'v9').state).toBe('nao-candidatado');
	expect(candidaturaForVaga(null, 'v1').state).toBe('nao-candidatado');
});

test('candidatos do Projeto: nome, e-mail e rótulo do candidato', () => {
	const candidatos = parseCandidatosBoard([
		{
			candidatura_id: 'c1',
			vaga_id: 'v1',
			vaga_titulo: 'Dev Front-end',
			candidato: { id: 'u2', nome: 'Bia', email: 'bia@example.com' },
			status: 'pendente',
			mensagem: 'Quero muito!',
			criado_em: '2026-01-02T10:00:00Z'
		},
		{
			candidatura_id: 'c2',
			vaga_id: 'v1',
			vaga_titulo: 'Dev Front-end',
			candidato: { id: 'u3', nome: '', email: 'caio@example.com' },
			status: 'selecionada',
			mensagem: null,
			criado_em: '2026-01-03T10:00:00Z'
		},
		{ candidatura_id: 'c3', status: 'desconhecido' }
	]);
	expect(candidatos).toHaveLength(2);
	expect(candidatos[0]).toMatchObject({
		candidaturaId: 'c1',
		vagaId: 'v1',
		vagaTitulo: 'Dev Front-end',
		candidatoId: 'u2',
		nome: 'Bia',
		email: 'bia@example.com',
		label: 'Bia',
		status: 'pendente'
	});
	expect(candidatos[1].label).toBe('caio@example.com');
	expect(parseCandidatosBoard(null)).toEqual([]);
});

test('formatação da vitrine: pagamento por hora, prazo e quantidade de pessoas', () => {
	expect(formatPagamentoPorHora(40)).toBe('R$ 40/hora');
	expect(formatPagamentoPorHora(0)).toBe('A combinar');
	expect(formatPrazoDias(1)).toBe('1 dia');
	expect(formatPrazoDias(15)).toBe('15 dias');
	expect(formatPrazoDias(null)).toBeNull();
	expect(formatQuantidadePessoas(1)).toBe('1 pessoa');
	expect(formatQuantidadePessoas(3)).toBe('3 pessoas');
	expect(candidatoVagaLabel('Dev Front-end')).toBe('Dev Front-end');
	expect(candidatoVagaLabel(null)).toBe('Vaga removida');
});
