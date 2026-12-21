/**
 * Contratação: Vagas, Constraints e Candidaturas (ADR 0002, item 4).
 *
 * Parsers puros para a vitrine `/oportunidades` e para a Contratação dentro
 * das Métricas do Projeto. Nada aqui inventa Vagas ou Candidaturas: payload
 * inválido é descartado e lista vazia continua lista vazia.
 */

import { formatCurrencyBRL } from './formatters.ts';

export type ConstraintTipo = 'dedicacao_exclusiva_horas_dia' | 'horario_fixo' | 'outra';

export type Constraint = {
	id: string;
	vagaId: string;
	tipo: ConstraintTipo;
	descricao: string | null;
	horasPorDia: number | null;
	horarioInicio: string | null;
	horarioFim: string | null;
	diasSemana: string | null;
	/** Texto pronto para o chip (o backend já manda `rotulo`). */
	rotulo: string;
};

export type VagaProjetoResumo = {
	id: string;
	title: string;
	description: string | null;
	desafio: string | null;
	prazoDias: number | null;
	estado: string;
};

export type Vaga = {
	id: string;
	boardId: string;
	titulo: string;
	descricao: string | null;
	quantidadePessoas: number;
	pagamentoPorHora: number;
	desafio: string | null;
	prazoDias: number | null;
	constraint: Constraint | null;
	board: VagaProjetoResumo | null;
	candidaturasCount: number;
	criadaEm: string | null;
};

export type Candidatura = {
	id: string;
	vagaId: string;
	candidatoId: string | null;
	mensagem: string | null;
	status: 'pendente' | 'selecionada' | 'rejeitada';
	selecionadaEm: string | null;
};

export type Candidato = {
	candidaturaId: string;
	vagaId: string;
	vagaTitulo: string | null;
	candidatoId: string | null;
	nome: string | null;
	email: string | null;
	/** Nome exibido do candidato (nome → e-mail → rótulo genérico). */
	label: string;
	status: 'pendente' | 'selecionada' | 'rejeitada';
	mensagem: string | null;
	criadoEm: string | null;
};

const CONSTRAINT_TIPOS: ConstraintTipo[] = ['dedicacao_exclusiva_horas_dia', 'horario_fixo', 'outra'];
const CANDIDATURA_STATUS = ['pendente', 'selecionada', 'rejeitada'] as const;

type Record_ = Record<string, unknown>;

function asRecord(value: unknown): Record_ | null {
	return value && typeof value === 'object' ? (value as Record_) : null;
}

function asString(value: unknown): string | null {
	return typeof value === 'string' && value.length > 0 ? value : null;
}

function asNumber(value: unknown): number | null {
	return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function asText(value: unknown): string | null {
	return typeof value === 'string' && value.trim().length > 0 ? value.trim() : null;
}

/** Rótulo de Constraint quando o payload não traz `rotulo` (mesma regra do backend). */
export function constraintRotulo(constraint: {
	tipo: ConstraintTipo;
	descricao: string | null;
	horasPorDia: number | null;
	horarioInicio: string | null;
	horarioFim: string | null;
	diasSemana: string | null;
}): string {
	if (constraint.descricao) return constraint.descricao;
	if (constraint.tipo === 'dedicacao_exclusiva_horas_dia' && constraint.horasPorDia) {
		return `Dedicação exclusiva de ${constraint.horasPorDia} h/dia`;
	}
	if (constraint.tipo === 'horario_fixo' && constraint.horarioInicio && constraint.horarioFim) {
		const dias = constraint.diasSemana ? ` nos dias ${constraint.diasSemana}` : '';
		return `Horário fixo ${constraint.horarioInicio}–${constraint.horarioFim}${dias}`;
	}
	return 'Constraint';
}

function parseConstraint(raw: unknown, vagaId: string): Constraint | null {
	const item = asRecord(raw);
	if (!item || typeof item.id !== 'string') return null;
	const tipo = CONSTRAINT_TIPOS.includes(item.tipo as ConstraintTipo)
		? (item.tipo as ConstraintTipo)
		: 'outra';
	const base = {
		id: item.id,
		vagaId: asString(item.vaga_id) ?? vagaId,
		tipo,
		descricao: asText(item.descricao),
		horasPorDia: asNumber(item.horas_por_dia),
		horarioInicio: asString(item.horario_inicio),
		horarioFim: asString(item.horario_fim),
		diasSemana: asString(item.dias_semana)
	};
	return { ...base, rotulo: asText(item.rotulo) ?? constraintRotulo(base) };
}

function parseVagaBoard(raw: unknown, boardId: string): VagaProjetoResumo | null {
	const board = asRecord(raw);
	if (!board || typeof board.id !== 'string') return null;
	return {
		id: board.id || boardId,
		title: asString(board.title) ?? 'Projeto',
		description: asText(board.description),
		desafio: asText(board.desafio),
		prazoDias: asNumber(board.prazo_dias),
		estado: asString(board.estado) ?? ''
	};
}

function parseVagaItem(raw: unknown): Vaga | null {
	const item = asRecord(raw);
	if (!item || typeof item.id !== 'string' || typeof item.titulo !== 'string') return null;
	const boardId = asString(item.board_id) ?? '';
	const board = parseVagaBoard(item.board, boardId);
	return {
		id: item.id,
		boardId: boardId || board?.id || '',
		titulo: item.titulo.trim() || 'Vaga',
		descricao: asText(item.descricao),
		quantidadePessoas: asNumber(item.quantidade_pessoas) ?? 1,
		pagamentoPorHora: asNumber(item.pagamento_por_hora) ?? 0,
		desafio: asText(item.desafio),
		prazoDias: asNumber(item.prazo_dias),
		constraint: parseConstraint(item.constraint, item.id),
		board,
		candidaturasCount: asNumber(item.candidaturas_count) ?? 0,
		criadaEm: asString(item.created_at)
	};
}

/** Vitrine (`GET /api/v1/vagas`): Vagas de Projetos em Contratação. */
export function parseVitrineVagas(payload: unknown): Vaga[] {
	if (!Array.isArray(payload)) return [];
	const vagas: Vaga[] = [];
	for (const raw of payload) {
		const vaga = parseVagaItem(raw);
		if (vaga) vagas.push(vaga);
	}
	return vagas;
}

/** Vagas de um Projeto (`GET /api/v1/contratacao/boards/{id}/vagas`). */
export function parseVagasBoard(payload: unknown): Vaga[] {
	if (!Array.isArray(payload)) return [];
	const vagas: Vaga[] = [];
	for (const raw of payload) {
		const vaga = parseVagaItem(raw);
		if (vaga) vagas.push(vaga);
	}
	return vagas;
}

/** Candidatura da pessoa logada (`GET /api/v1/candidaturas`). */
export function parseMinhasCandidaturas(payload: unknown): Candidatura[] {
	if (!Array.isArray(payload)) return [];
	const items: Candidatura[] = [];
	for (const raw of payload) {
		const item = asRecord(raw);
		if (!item || typeof item.id !== 'string' || typeof item.vaga_id !== 'string') continue;
		if (!CANDIDATURA_STATUS.includes(item.status as (typeof CANDIDATURA_STATUS)[number])) continue;
		items.push({
			id: item.id,
			vagaId: item.vaga_id,
			candidatoId: asString(item.candidato_id),
			mensagem: asText(item.mensagem),
			status: item.status as Candidatura['status'],
			selecionadaEm: asString(item.selecionada_em)
		});
	}
	return items;
}

/** Candidatos do Projeto (`GET /api/v1/contratacao/boards/{id}/candidatos`). */
export function parseCandidatosBoard(payload: unknown): Candidato[] {
	if (!Array.isArray(payload)) return [];
	const items: Candidato[] = [];
	for (const raw of payload) {
		const item = asRecord(raw);
		if (!item || typeof item.candidatura_id !== 'string') continue;
		if (!CANDIDATURA_STATUS.includes(item.status as (typeof CANDIDATURA_STATUS)[number])) continue;
		const candidato = asRecord(item.candidato);
		const nome = asText(candidato?.nome);
		const email = asText(candidato?.email);
		items.push({
			candidaturaId: item.candidatura_id,
			vagaId: asString(item.vaga_id) ?? '',
			vagaTitulo: asText(item.vaga_titulo),
			candidatoId: asString(candidato?.id),
			nome,
			email,
			label: nome ?? email ?? 'Candidato',
			status: item.status as Candidato['status'],
			mensagem: asText(item.mensagem),
			criadoEm: asString(item.criado_em)
		});
	}
	return items;
}

export type CandidaturaEstado =
	| { state: 'nao-candidatado' }
	| { state: 'candidatado'; candidatura: Candidatura }
	| { state: 'selecionada'; candidatura: Candidatura }
	| { state: 'rejeitada'; candidatura: Candidatura };

/** Estado da própria Candidatura numa Vaga (para o card da vitrine). */
export function candidaturaForVaga(
	vagas: readonly Candidatura[] | null | undefined,
	vagaId: string
): CandidaturaEstado {
	const candidatura = (vagas ?? []).find((item) => item.vagaId === vagaId);
	if (!candidatura) return { state: 'nao-candidatado' };
	if (candidatura.status === 'selecionada') return { state: 'selecionada', candidatura };
	if (candidatura.status === 'rejeitada') return { state: 'rejeitada', candidatura };
	return { state: 'candidatado', candidatura };
}

/** Salário/valor por hora formatado via `Intl.NumberFormat` (0 = "A combinar"). */
export function formatPagamentoPorHora(value: number): string {
	if (!Number.isFinite(value) || value <= 0) return 'A combinar';
	return `${formatCurrencyBRL(value)}/hora`;
}

/** Prazo em dias formatado (singular/plural). */
export function formatPrazoDias(dias: number | null): string | null {
	if (dias === null || dias <= 0) return null;
	return dias === 1 ? '1 dia' : `${dias} dias`;
}

/** Quantidade de pessoas da Vaga ("1 pessoa" / "3 pessoas"). */
export function formatQuantidadePessoas(quantidade: number): string {
	if (quantidade === 1) return '1 pessoa';
	return `${quantidade} pessoas`;
}

/**
 * Título de uma Candidatura no funil: nome do candidato + Vaga de origem.
 * O funil agrupa por Vaga; quem não tem Vaga identificada é "Vaga removida".
 */
export function candidatoVagaLabel(vagaTitulo: string | null): string {
	return vagaTitulo && vagaTitulo.trim() ? vagaTitulo.trim() : 'Vaga removida';
}

// --- Busca e filtros sincronizados na URL (/oportunidades) ---

export type OportunidadesFiltro = 'todas' | 'minhas';

export type OportunidadesQuery = {
	q: string;
	projeto: string | null;
	filtro: OportunidadesFiltro;
};

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Lê `?q=&projeto=&filtro=minhas` de forma segura (ignora valores inválidos). */
export function parseOportunidadesQuery(params: URLSearchParams): OportunidadesQuery {
	const rawQ = params.get('q') ?? '';
	const q = rawQ.trim();
	const rawProjeto = params.get('projeto') ?? '';
	const projeto = UUID_RE.test(rawProjeto) ? rawProjeto : null;
	const filtro: OportunidadesFiltro = params.get('filtro') === 'minhas' ? 'minhas' : 'todas';
	return { q, projeto, filtro };
}

/** Constrói a query string limpa para `/oportunidades`. */
export function buildOportunidadesSearch(query: OportunidadesQuery): string {
	const params = new URLSearchParams();
	const q = query.q.trim();
	if (q) params.set('q', q);
	if (query.projeto) params.set('projeto', query.projeto);
	if (query.filtro === 'minhas') params.set('filtro', 'minhas');
	const str = params.toString();
	return str ? `?${str}` : '';
}

/** Projetos únicos presentes nas Vagas da vitrine, ordenados por título. */
export function extractVagaProjetos(vagas: readonly Vaga[]): { id: string; title: string }[] {
	const seen = new Map<string, string>();
	for (const vaga of vagas) {
		if (!vaga.boardId || seen.has(vaga.boardId)) continue;
		seen.set(vaga.boardId, vaga.board?.title ?? 'Projeto');
	}
	return [...seen.entries()]
		.map(([id, title]) => ({ id, title }))
		.sort((a, b) => a.title.localeCompare(b.title, 'pt-BR'));
}

/** Filtra Vagas da vitrine por busca textual, Projeto e minhas Candidaturas. */
export function filterVitrineVagas(
	vagas: readonly Vaga[],
	minhasCandidaturas: readonly Candidatura[],
	query: OportunidadesQuery
): Vaga[] {
	const needle = query.q.trim().toLocaleLowerCase('pt-BR');
	const candidaturasIds = new Set(minhasCandidaturas.map((c) => c.vagaId));

	return vagas.filter((vaga) => {
		if (query.projeto && vaga.boardId !== query.projeto) return false;
		if (query.filtro === 'minhas' && !candidaturasIds.has(vaga.id)) return false;
		if (!needle) return true;
		const haystack = [
			vaga.titulo,
			vaga.descricao ?? '',
			vaga.desafio ?? '',
			vaga.board?.title ?? '',
			vaga.constraint?.rotulo ?? ''
		]
			.join(' ')
			.toLocaleLowerCase('pt-BR');
		return haystack.includes(needle);
	});
}
