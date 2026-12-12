export type HourTotal = {
	board_id: string;
	board_title: string;
	total_duration_seconds: number;
	sessions_count: number;
	last_session_at: string | null;
};

export type BoardMemberHours = {
	user: { id: string; email: string; nome: string | null };
	total_duration_seconds: number;
	sessions_count: number;
};

export type BoardHours = {
	board_id: string;
	board_title: string;
	total_duration_seconds: number;
	members: BoardMemberHours[];
};

export type HoursSummary = {
	total_duration_seconds: number;
	sessions_count: number;
	projects: HourTotal[];
};

export type SessionHistory = {
	id: string;
	task_id: string | null;
	task_title: string | null;
	board_id: string;
	board_title: string;
	started_at: string;
	ended_at: string;
	duration_seconds: number;
};

export type SessionPage = {
	items: SessionHistory[];
	next_cursor: string | null;
	has_more: boolean;
};

export type ActiveSession = {
	id: string;
	task_title: string | null;
	board_title: string | null;
	started_at: string;
};

export type ProjetoOpcao = {
	id: string;
	title: string;
};

export const PERIODOS = [
	{ value: '30d', label: 'Últimos 30 dias' },
	{ value: 'mes', label: 'Mês atual' },
	{ value: 'tudo', label: 'Tudo' }
] as const;

export type PeriodoPreset = (typeof PERIODOS)[number]['value'];

const SAO_PAULO = 'America/Sao_Paulo';

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function isNonNegativeNumber(value: unknown): value is number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

export function parseHourTotals(payload: unknown): HourTotal[] {
	if (!Array.isArray(payload)) return [];

	return payload.flatMap((item) => {
		const total = asRecord(item);
		if (
			!total ||
			typeof total.board_id !== 'string' ||
			typeof total.board_title !== 'string' ||
			!isNonNegativeNumber(total.total_duration_seconds) ||
			!isNonNegativeNumber(total.sessions_count)
		) {
			return [];
		}
		return [
			{
				board_id: total.board_id,
				board_title: total.board_title,
				total_duration_seconds: total.total_duration_seconds,
				sessions_count: total.sessions_count,
				last_session_at: typeof total.last_session_at === 'string' ? total.last_session_at : null
			}
		];
	});
}

export function parseBoardHours(payload: unknown): BoardHours | null {
	const board = asRecord(payload);
	if (
		!board ||
		typeof board.board_id !== 'string' ||
		typeof board.board_title !== 'string' ||
		!isNonNegativeNumber(board.total_duration_seconds) ||
		!Array.isArray(board.members)
	) {
		return null;
	}

	const members = board.members.flatMap((item) => {
		const member = asRecord(item);
		const user = asRecord(member?.user);
		if (
			!member ||
			!user ||
			typeof user.id !== 'string' ||
			typeof user.email !== 'string' ||
			!isNonNegativeNumber(member.total_duration_seconds) ||
			!isNonNegativeNumber(member.sessions_count)
		) {
			return [];
		}
		return [
			{
				user: {
					id: user.id,
					email: user.email,
					nome: typeof user.nome === 'string' ? user.nome : null
				},
				total_duration_seconds: member.total_duration_seconds,
				sessions_count: member.sessions_count
			}
		];
	});

	return {
		board_id: board.board_id,
		board_title: board.board_title,
		total_duration_seconds: board.total_duration_seconds,
		members
	};
}

export function formatHours(totalSeconds: number): string {
	const safe = Math.max(0, Math.floor(totalSeconds));
	const hours = Math.floor(safe / 3600);
	const minutes = Math.floor((safe % 3600) / 60);
	return hours > 0 ? `${hours}h ${String(minutes).padStart(2, '0')}min` : `${minutes}min`;
}

function isTimestamp(value: unknown): value is string {
	return typeof value === 'string' && !Number.isNaN(Date.parse(value));
}

function parseSession(value: unknown): SessionHistory | null {
	const session = asRecord(value);
	if (
		!session ||
		typeof session.id !== 'string' ||
		typeof session.board_id !== 'string' ||
		typeof session.board_title !== 'string' ||
		!isTimestamp(session.started_at) ||
		!isTimestamp(session.ended_at) ||
		!isNonNegativeNumber(session.duration_seconds)
	) {
		return null;
	}

	return {
		id: session.id,
		task_id: typeof session.task_id === 'string' ? session.task_id : null,
		task_title: typeof session.task_title === 'string' ? session.task_title : null,
		board_id: session.board_id,
		board_title: session.board_title,
		started_at: session.started_at,
		ended_at: session.ended_at,
		duration_seconds: session.duration_seconds
	};
}

export function parseHoursSummary(payload: unknown): HoursSummary | null {
	const resumo = asRecord(payload);
	if (!resumo) return null;
	if ('total_duration_seconds' in resumo && !isNonNegativeNumber(resumo.total_duration_seconds)) {
		return null;
	}
	if ('sessions_count' in resumo && !isNonNegativeNumber(resumo.sessions_count)) {
		return null;
	}

	const projects = parseHourTotals(resumo.projects);
	return {
		total_duration_seconds: isNonNegativeNumber(resumo.total_duration_seconds)
			? resumo.total_duration_seconds
			: projects.reduce((total, project) => total + project.total_duration_seconds, 0),
		sessions_count: isNonNegativeNumber(resumo.sessions_count)
			? resumo.sessions_count
			: projects.reduce((total, project) => total + project.sessions_count, 0),
		projects
	};
}

export function parseSessionPage(payload: unknown): SessionPage | null {
	const page = asRecord(payload);
	if (!page || !Array.isArray(page.items)) return null;

	return {
		items: page.items.flatMap((item) => {
			const session = parseSession(item);
			return session ? [session] : [];
		}),
		next_cursor: typeof page.next_cursor === 'string' ? page.next_cursor : null,
		has_more: page.has_more === true
	};
}

export function parseActiveSession(payload: unknown): ActiveSession | null {
	const session = asRecord(payload);
	if (!session || typeof session.id !== 'string' || !isTimestamp(session.started_at)) {
		return null;
	}

	return {
		id: session.id,
		task_title: typeof session.task_title === 'string' ? session.task_title : null,
		board_title: typeof session.board_title === 'string' ? session.board_title : null,
		started_at: session.started_at
	};
}

export function parseProjetos(payload: unknown): ProjetoOpcao[] {
	if (!Array.isArray(payload)) return [];

	return payload.flatMap((item) => {
		const projeto = asRecord(item);
		if (!projeto || typeof projeto.id !== 'string' || typeof projeto.title !== 'string') {
			return [];
		}
		return [{ id: projeto.id, title: projeto.title }];
	});
}

export function parsePeriodo(value: unknown): PeriodoPreset {
	return PERIODOS.some((periodo) => periodo.value === value)
		? (value as PeriodoPreset)
		: 'tudo';
}

type DataLocal = { ano: number; mes: number; dia: number };

function dataEmSaoPaulo(agora: Date): DataLocal {
	const partes = new Intl.DateTimeFormat('en-CA', {
		timeZone: SAO_PAULO,
		year: 'numeric',
		month: '2-digit',
		day: '2-digit'
	}).formatToParts(agora);
	const valor = (tipo: Intl.DateTimeFormatPartTypes) =>
		Number(partes.find((parte) => parte.type === tipo)?.value ?? 0);

	return { ano: valor('year'), mes: valor('month'), dia: valor('day') };
}

function deslocarDias(data: DataLocal, dias: number): DataLocal {
	const deslocada = new Date(Date.UTC(data.ano, data.mes - 1, data.dia + dias));
	return {
		ano: deslocada.getUTCFullYear(),
		mes: deslocada.getUTCMonth() + 1,
		dia: deslocada.getUTCDate()
	};
}

function inicioDoDia(data: DataLocal): string {
	const mes = String(data.mes).padStart(2, '0');
	const dia = String(data.dia).padStart(2, '0');
	return `${data.ano}-${mes}-${dia}T00:00:00`;
}

export function intervaloDoPeriodo(
	periodo: PeriodoPreset,
	agora: Date = new Date()
): { inicio: string; fim: string } | null {
	if (periodo === 'tudo') return null;

	const hoje = dataEmSaoPaulo(agora);
	if (periodo === 'mes') {
		const proximoMes =
			hoje.mes === 12
				? { ano: hoje.ano + 1, mes: 1, dia: 1 }
				: { ano: hoje.ano, mes: hoje.mes + 1, dia: 1 };
		return {
			inicio: inicioDoDia({ ...hoje, dia: 1 }),
			fim: inicioDoDia(proximoMes)
		};
	}

	return {
		inicio: inicioDoDia(deslocarDias(hoje, -29)),
		fim: inicioDoDia(deslocarDias(hoje, 1))
	};
}

export function formatarDataHora(value: string): string {
	const data = new Date(value);
	if (Number.isNaN(data.getTime())) return '';

	const partes = new Intl.DateTimeFormat('en-GB', {
		timeZone: SAO_PAULO,
		day: '2-digit',
		month: '2-digit',
		year: 'numeric',
		hour: '2-digit',
		minute: '2-digit',
		hourCycle: 'h23'
	}).formatToParts(data);
	const valor = (tipo: Intl.DateTimeFormatPartTypes) =>
		partes.find((parte) => parte.type === tipo)?.value ?? '';

	return `${valor('day')}/${valor('month')}/${valor('year')} ${valor('hour')}:${valor('minute')}`;
}
