import { projectMemberLabel, type ProjetoResumo } from './projeto.ts';

/**
 * Métricas do Projeto (ADR 0002; ADR 0001).
 *
 * Cada número declara a sua fonte: progresso e entregas vêm das Tarefas do
 * Quadro; o tempo por Tarefa vem do **Companion** (rotulado e separado do
 * **Ponto**, que é registrado por Projeto e nunca é somado ao Companion).
 * Nenhuma resposta daqui carrega imagens/Evidências.
 */

// --- Tempo do Companion por Tarefa ---

export type CompanionTaskTime = {
	taskId: string | null;
	taskTitle: string;
	columnName: string | null;
	durationSeconds: number;
	sessionsCount: number;
};

export type BoardCompanionTime = {
	boardId: string | null;
	sourceLabel: 'Companion';
	totalDurationSeconds: number;
	tasks: CompanionTaskTime[];
};

type Record_ = Record<string, unknown>;

function asRecord(value: unknown): Record_ | null {
	return value && typeof value === 'object' ? (value as Record_) : null;
}

function asString(value: unknown): string | null {
	return typeof value === 'string' && value.length > 0 ? value : null;
}

function asSeconds(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : 0;
}

function parseCompanionTaskTime(raw: unknown): CompanionTaskTime | null {
	const item = asRecord(raw);
	if (!item) return null;
	const taskTitle = asString(item.task_title) ?? 'Tarefa removida';
	return {
		taskId: asString(item.task_id),
		taskTitle,
		columnName: asString(item.column_name),
		durationSeconds: asSeconds(item.duration_seconds),
		sessionsCount: typeof item.sessions_count === 'number' ? item.sessions_count : 0
	};
}

export function parseBoardCompanionTime(payload: unknown): BoardCompanionTime | null {
	const record = asRecord(payload);
	if (!record || typeof record.total_duration_seconds !== 'number') return null;
	const tasks = Array.isArray(record.tasks)
		? record.tasks.flatMap((raw) => {
				const item = parseCompanionTaskTime(raw);
				return item ? [item] : [];
			})
		: [];
	return {
		boardId: asString(record.board_id),
		sourceLabel: 'Companion',
		totalDurationSeconds: asSeconds(record.total_duration_seconds),
		tasks
	};
}

export function companionTimeForTask(
	data: BoardCompanionTime | null,
	taskId: string
): CompanionTaskTime | null {
	if (!data) return null;
	return data.tasks.find((item) => item.taskId === taskId) ?? null;
}

// --- Tempo do Ponto no Projeto ---

export type BoardPontoTime = {
	boardId: string | null;
	sourceLabel: 'Ponto';
	totalDurationSeconds: number;
	entriesCount: number;
};

/**
 * `GET /api/v1/ponto/boards/{board_id}/ponto-time`: tempo do **Ponto** no
 * Projeto (fonte rotulada "Ponto"). Nunca é somado ao tempo do Companion.
 */
export function parseBoardPontoTime(payload: unknown): BoardPontoTime | null {
	const record = asRecord(payload);
	if (!record) return null;
	if (typeof record.total_duration_seconds !== 'number') return null;
	if (record.total_duration_seconds < 0) return null;
	if (record.source !== undefined && record.source !== 'ponto') return null;
	return {
		boardId: asString(record.board_id),
		sourceLabel: 'Ponto',
		totalDurationSeconds: Math.round(record.total_duration_seconds),
		entriesCount:
			typeof record.entries_count === 'number' && record.entries_count >= 0
				? Math.round(record.entries_count)
				: 0
	};
}

// --- Entregas por Membro do Projeto ---

export type EntregaRow = {
	userId: string | null;
	label: string;
	doneCount: number;
	taskCount: number;
	progress: number;
};

/**
 * Entregas por Membro do Projeto: Tarefas concluídas / total de Tarefas do
 * membro. Cliente (`viewer`) não trabalha no Quadro, então fica fora; Tarefas
 * sem responsável viram a linha "Sem responsável" para o total bater com o
 * progresso do Projeto.
 */
export function buildEntregaRowsByMember(projeto: ProjetoResumo): EntregaRow[] {
	const rows = new Map<string | null, EntregaRow>();
	const members = projeto.members.filter((member) => member.role !== 'viewer');
	for (const member of members) {
		rows.set(member.userId, {
			userId: member.userId,
			label: projectMemberLabel(member.label, member.email, null),
			doneCount: 0,
			taskCount: 0,
			progress: 0
		});
	}

	for (const column of projeto.columns) {
		for (const task of column.tasks) {
			const assignee = task.assignee_id;
			let row = rows.get(assignee);
			if (!row) {
				const member = members.find((item) => item.userId === assignee);
				row = {
					userId: assignee,
					label: member
						? projectMemberLabel(member.label, member.email, null)
						: 'Sem responsável',
					doneCount: 0,
					taskCount: 0,
					progress: 0
				};
				rows.set(assignee, row);
			}
			row.taskCount += 1;
			if (column.status === 'done') row.doneCount += 1;
		}
	}

	return [...rows.values()].map((row) => ({
		...row,
		progress: row.taskCount > 0 ? Math.round((row.doneCount / row.taskCount) * 100) : 0
	}));
}

// --- Funil de Candidaturas ---

export type CandidaturaStatus = 'pendente' | 'selecionada' | 'rejeitada';

const CANDIDATURA_STATUS: CandidaturaStatus[] = ['pendente', 'selecionada', 'rejeitada'];

export type Candidatura = {
	id: string;
	vagaId: string | null;
	candidatoId: string | null;
	status: CandidaturaStatus;
	mensagem: string | null;
};

export type Candidato = {
	candidaturaId: string;
	vagaId: string | null;
	vagaTitulo: string | null;
	candidateLabel: string;
	status: CandidaturaStatus;
	mensagem: string | null;
	criadoEm: string | null;
};

export type FunnelStep = {
	key: 'total' | CandidaturaStatus;
	label: string;
	count: number;
	tone: 'neutral' | 'warning' | 'success' | 'danger';
};

export function parseCandidaturas(payload: unknown): Candidatura[] {
	if (!Array.isArray(payload)) return [];
	const items: Candidatura[] = [];
	for (const raw of payload) {
		const item = asRecord(raw);
		if (!item || typeof item.id !== 'string') continue;
		if (!CANDIDATURA_STATUS.includes(item.status as CandidaturaStatus)) continue;
		items.push({
			id: item.id,
			vagaId: asString(item.vaga_id),
			candidatoId: asString(item.candidato_id),
			status: item.status as CandidaturaStatus,
			mensagem: asString(item.mensagem)
		});
	}
	return items;
}

export function parseCandidates(payload: unknown): Candidato[] {
	if (!Array.isArray(payload)) return [];
	const items: Candidato[] = [];
	for (const raw of payload) {
		const item = asRecord(raw);
		if (!item || typeof item.candidatura_id !== 'string') continue;
		if (!CANDIDATURA_STATUS.includes(item.status as CandidaturaStatus)) continue;
		const candidato = asRecord(item.candidato);
		items.push({
			candidaturaId: item.candidatura_id,
			vagaId: asString(item.vaga_id),
			vagaTitulo: asString(item.vaga_titulo),
			candidateLabel: projectMemberLabel(
				asString(candidato?.nome),
				asString(candidato?.email),
				null
			),
			status: item.status as CandidaturaStatus,
			mensagem: asString(item.mensagem),
			criadoEm: asString(item.criado_em)
		});
	}
	return items;
}

/**
 * Funil de Candidaturas: total → pendentes → selecionadas → rejeitadas. O
 * funil só aparece quando há Candidaturas (o backend devolve lista vazia).
 */
export function buildFunnelSteps(candidaturas: readonly { status: CandidaturaStatus }[]): FunnelStep[] {
	if (candidaturas.length === 0) return [];
	let pendente = 0;
	let selecionada = 0;
	let rejeitada = 0;
	for (const candidatura of candidaturas) {
		if (candidatura.status === 'pendente') pendente += 1;
		else if (candidatura.status === 'selecionada') selecionada += 1;
		else if (candidatura.status === 'rejeitada') rejeitada += 1;
	}
	return [
		{ key: 'total', label: 'Candidaturas recebidas', count: candidaturas.length, tone: 'neutral' },
		{ key: 'pendente', label: 'Aguardando análise', count: pendente, tone: 'warning' },
		{ key: 'selecionada', label: 'Selecionadas', count: selecionada, tone: 'success' },
		{ key: 'rejeitada', label: 'Rejeitadas', count: rejeitada, tone: 'danger' }
	];
}

// --- Histórico de auditoria da Tarefa ---

export type AuditAction = 'CREATED' | 'UPDATED' | 'DELETED' | 'MOVED' | string;

export type AuditLog = {
	id: string;
	taskId: string | null;
	taskTitle: string | null;
	userId: string;
	action: string;
	actionLabel: string;
	changes: string | null;
	createdAt: string;
};

const ACTION_LABELS: Record<string, string> = {
	CREATED: 'Tarefa criada',
	UPDATED: 'Tarefa atualizada',
	MOVED: 'Tarefa movida',
	DELETED: 'Tarefa excluída'
};

export function auditActionLabel(action: string): string {
	return ACTION_LABELS[action.toUpperCase()] ?? 'Tarefa atualizada';
}

export function parseAuditLogs(payload: unknown): AuditLog[] {
	if (!Array.isArray(payload)) return [];
	const logs: AuditLog[] = [];
	for (const raw of payload) {
		const item = asRecord(raw);
		if (!item || typeof item.id !== 'string' || typeof item.action !== 'string') continue;
		if (typeof item.created_at !== 'string') continue;
		logs.push({
			id: item.id,
			taskId: asString(item.task_id),
			taskTitle: asString(item.task_title),
			userId: asString(item.user_id) ?? '',
			action: item.action,
			actionLabel: auditActionLabel(item.action),
			changes: asString(item.changes),
			createdAt: item.created_at
		});
	}
	return logs.sort(
		(left, right) => new Date(right.createdAt).getTime() - new Date(left.createdAt).getTime()
	);
}

