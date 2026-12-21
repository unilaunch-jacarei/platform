import { expect, test } from 'bun:test';
import { formatDuration } from './atividade.ts';
import {
	buildEntregaRowsByMember,
	buildFunnelSteps,
	companionTimeForTask,
	parseAuditLogs,
	parseBoardCompanionTime,
	parseCandidates,
	parseCandidaturas,
	parseBoardPontoTime
} from './metricas.ts';
import type { ProjetoResumo } from './projeto.ts';
import { parseProjetoResumo } from './projeto.ts';

const projeto = (overrides: Record<string, unknown> = {}): ProjetoResumo =>
	parseProjetoResumo({
		id: 'p1',
		title: 'Projeto Alfa',
		owner_id: 'u1',
		columns: [
			{
				id: 'c1',
				name: 'A Fazer',
				status: 'backlog',
				tasks: [
					{ id: 't1', column_id: 'c1', title: 'Fazer landing', assignee_id: 'u2' },
					{ id: 't2', column_id: 'c1', title: 'Sem dono', assignee_id: null }
				]
			},
			{
				id: 'c2',
				name: 'Concluído',
				status: 'done',
				tasks: [{ id: 't3', column_id: 'c2', title: 'Entregar API', assignee_id: 'u2' }]
			}
		],
		members: [
			{ id: 'm1', user_id: 'u1', role: 'owner', user: { nome: 'Lia', email: 'lia@example.com' } },
			{ id: 'm2', user_id: 'u2', role: 'member', user: { nome: 'Bia', email: 'bia@example.com' } },
			{
				id: 'm3',
				user_id: 'u3',
				role: 'viewer',
				user: { nome: 'Caio', email: 'caio@example.com' }
			}
		],
		...overrides
	})!;

test('tempo do Companion por Tarefa: agrega por tarefa e mantém a fonte rotulada', () => {
	const dados = parseBoardCompanionTime({
		board_id: 'p1',
		board_title: 'Projeto Alfa',
		source: 'companion',
		total_duration_seconds: 5400,
		tasks: [
			{
				task_id: 't1',
				task_title: 'Fazer landing',
				column_name: 'Em andamento',
				duration_seconds: 3600,
				sessions_count: 2
			},
			{
				task_id: null,
				task_title: 'Tarefa removida',
				duration_seconds: 1800,
				sessions_count: 1
			}
		]
	});

	expect(dados).not.toBeNull();
	expect(dados!.boardId).toBe('p1');
	expect(dados!.sourceLabel).toBe('Companion');
	expect(dados!.totalDurationSeconds).toBe(5400);
	expect(dados!.tasks).toHaveLength(2);
	expect(dados!.tasks[0]).toEqual({
		taskId: 't1',
		taskTitle: 'Fazer landing',
		columnName: 'Em andamento',
		durationSeconds: 3600,
		sessionsCount: 2
	});
	expect(dados!.tasks[1].taskId).toBeNull();
});

test('tempo do Companion por Tarefa: descarta payloads inválidos e ausentes', () => {
	expect(parseBoardCompanionTime(null)).toBeNull();
	expect(parseBoardCompanionTime({})).toBeNull();
	// Payload mínimo válido sem sessões: total 0 e nenhuma Tarefa.
	const vazio = parseBoardCompanionTime({ total_duration_seconds: 0, tasks: [] });
	expect(vazio).not.toBeNull();
	expect(vazio!.totalDurationSeconds).toBe(0);
	expect(vazio!.tasks).toEqual([]);
	const soTotal = parseBoardCompanionTime({ total_duration_seconds: 10 });
	expect(soTotal!.tasks).toEqual([]);
});

test('tempo do Companion por Tarefa: busca o tempo da tarefa aberta', () => {
	const dados = parseBoardCompanionTime({
		total_duration_seconds: 5400,
		tasks: [
			{ task_id: 't1', task_title: 'Fazer landing', duration_seconds: 3600, sessions_count: 2 }
		]
	})!;
	expect(companionTimeForTask(dados, 't1')?.durationSeconds).toBe(3600);
	expect(companionTimeForTask(dados, 't2')).toBeNull();
	expect(companionTimeForTask(null, 't1')).toBeNull();
});

test('entregas por Membro do Projeto: conta concluídas e total por membro', () => {
	const p = projeto();
	const linhas = buildEntregaRowsByMember(p);
	const bia = linhas.find((linha) => linha.userId === 'u2')!;
	const lia = linhas.find((linha) => linha.userId === 'u1')!;
	expect(bia).toMatchObject({ label: 'Bia', doneCount: 1, taskCount: 2, progress: 50 });
	expect(lia).toMatchObject({ label: 'Lia', doneCount: 0, taskCount: 0, progress: 0 });
	// Sem responsável vira linha própria para o total fechar com o do Projeto.
	const semDono = linhas.find((linha) => linha.userId === null)!;
	expect(semDono).toMatchObject({ label: 'Sem responsável', taskCount: 1, doneCount: 0 });
});

test('entregas por Membro do Projeto: Cliente (viewer) não aparece como quem entrega', () => {
	const p = projeto();
	const linhas = buildEntregaRowsByMember(p);
	expect(linhas.some((linha) => linha.userId === 'u3')).toBe(false);
});

test('funil de Candidaturas: conta por status e nunca inventa etapas', () => {
	const passos = buildFunnelSteps([
		{ status: 'pendente' },
		{ status: 'pendente' },
		{ status: 'selecionada' },
		{ status: 'rejeitada' }
	]);
	expect(passos.map((passo) => [passo.key, passo.count])).toEqual([
		['total', 4],
		['pendente', 2],
		['selecionada', 1],
		['rejeitada', 1]
	]);
	expect(passos.every((passo) => passo.label.length > 0)).toBe(true);
	expect(buildFunnelSteps([])).toEqual([]);
});

test('funil de Candidaturas: interpreta o payload do backend', () => {
	const candidaturas = parseCandidaturas([
		{ id: 'c1', vaga_id: 'v1', candidato_id: 'u2', status: 'pendente', mensagem: 'Oi!' },
		{ id: 'c2', vaga_id: 'v1', candidato_id: 'u3', status: 'selecionada' },
		{ id: 'x', status: 'status-inesperado' }
	]);
	expect(candidaturas).toHaveLength(2);
	expect(candidaturas[0]).toMatchObject({ id: 'c1', vagaId: 'v1', status: 'pendente' });

	const candidatos = parseCandidates([
		{
			candidatura_id: 'c1',
			vaga_id: 'v1',
			vaga_titulo: 'Dev Front-end',
			candidato: { id: 'u2', nome: 'Bia', email: 'bia@example.com' },
			status: 'pendente',
			mensagem: null,
			criado_em: '2026-01-02T10:00:00Z'
		}
	]);
	expect(candidatos).toHaveLength(1);
	expect(candidatos[0]).toMatchObject({
		candidaturaId: 'c1',
		vagaTitulo: 'Dev Front-end',
		candidateLabel: 'Bia',
		status: 'pendente'
	});
	expect(parseCandidaturas(null)).toEqual([]);
	expect(parseCandidates(null)).toEqual([]);
});

test('auditoria da Tarefa: interpreta logs e rotula as ações em PT-BR', () => {
	const logs = parseAuditLogs([
		{
			id: 'l1',
			task_id: 't1',
			task_title: 'Fazer landing',
			user_id: 'u1',
			action: 'UPDATED',
			changes: '{"title": ...}',
			created_at: '2026-01-01T10:00:00Z'
		},
		{
			id: 'l2',
			task_id: 't1',
			task_title: 'Fazer landing',
			user_id: 'u1',
			action: 'CREATED',
			changes: null,
			created_at: '2026-01-01T09:00:00Z'
		}
	]);
	expect(logs).toHaveLength(2);
	expect(logs[0].actionLabel).toBe('Tarefa atualizada');
	expect(logs[1].actionLabel).toBe('Tarefa criada');
	expect(parseAuditLogs(null)).toEqual([]);
});

test('formata duração do tempo por Tarefa em PT-BR', () => {
	expect(formatDuration(0)).toBe('0min');
	expect(formatDuration(3600)).toBe('1h');
	expect(formatDuration(5400)).toBe('1h 30min');
});

test('tempo do Ponto por Projeto: fonte rotulada, separada do Companion', () => {
	const dados = parseBoardPontoTime({
		board_id: 'p1',
		board_title: 'Projeto Alfa',
		source: 'ponto',
		total_duration_seconds: 3600,
		entries_count: 3
	});
	expect(dados).toEqual({
		boardId: 'p1',
		sourceLabel: 'Ponto',
		totalDurationSeconds: 3600,
		entriesCount: 3
	});
});

test('tempo do Ponto: payload inválido é descartado (nunca inventa número)', () => {
	expect(parseBoardPontoTime(null)).toBeNull();
	expect(parseBoardPontoTime({ board_id: 'p1' })).toBeNull();
	expect(parseBoardPontoTime({ total_duration_seconds: -1 })).toBeNull();
	expect(parseBoardPontoTime({ total_duration_seconds: 100, source: 'companion' })).toBeNull();
});
