/**
 * Feed de Atividade (GLOSSARY): linha do tempo de sinais reais dos Projetos
 * de um participante — entregas e movimentações de Tarefas, Ponto e tempo do
 * Companion. O Ponto e o Companion nunca são somados (ADR 0001); cada sinal
 * mantém a sua fonte rotulada.
 */

export type ActivitySource = 'projeto' | 'ponto' | 'companion';

export type ActivityActor = {
	id: string;
	nome: string | null;
	email: string | null;
};

export type ActivityTone = 'neutral' | 'brand' | 'success' | 'info';

export type ActivityItem = {
	id: string;
	source: ActivitySource;
	sourceLabel: string;
	sourceTone: ActivityTone;
	/** Verbo da frase: "{ator} {verbo} {alvo}". */
	verb: string;
	actorName: string;
	/** Alvo clicável (Tarefa, Projeto). */
	target: string | null;
	targetHref: string | null;
	boardId: string | null;
	boardTitle: string | null;
	taskTitle: string | null;
	detail: string | null;
	durationSeconds: number | null;
	isDelivery: boolean;
	createdAt: string;
};

const SOURCES: ActivitySource[] = ['projeto', 'ponto', 'companion'];

const SOURCE_META: Record<ActivitySource, { label: string; tone: ActivityTone }> = {
	projeto: { label: 'Projeto', tone: 'neutral' },
	ponto: { label: 'Ponto', tone: 'info' },
	companion: { label: 'Companion', tone: 'brand' }
};

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function asString(value: unknown): string | null {
	return typeof value === 'string' && value.length > 0 ? value : null;
}

function parseActor(value: unknown): ActivityActor | null {
	const actor = asRecord(value);
	if (!actor || typeof actor.id !== 'string') return null;
	return {
		id: actor.id,
		nome: asString(actor.nome),
		email: asString(actor.email)
	};
}

function actorLabel(actor: ActivityActor | null): string {
	if (!actor) return 'Alguém';
	return actor.nome ?? actor.email ?? 'Alguém';
}

function isDeliveryDetail(detail: string | null): boolean {
	if (!detail) return false;
	const normalized = detail.toLocaleLowerCase('pt-BR');
	return normalized.includes('conclu') || normalized.includes('entreg');
}

type ItemPhrase = {
	verb: string;
	target: string | null;
	targetHref: string | null;
	isDelivery: boolean;
};

function describeItem(
	source: ActivitySource,
	action: string,
	item: {
		boardId: string | null;
		taskId: string | null;
		taskTitle: string | null;
		boardTitle: string | null;
		detail: string | null;
	}
): ItemPhrase {
	if (source === 'ponto') {
		return {
			verb: 'registrou Ponto no Projeto',
			target: item.boardTitle,
			targetHref: item.boardId ? `/projetos/${item.boardId}` : null,
			isDelivery: false
		};
	}
	if (source === 'companion') {
		return {
			verb: 'trabalhou na Tarefa',
			target: item.taskTitle ?? item.boardTitle,
			targetHref: item.boardId ? `/projetos/${item.boardId}/quadro` : null,
			isDelivery: false
		};
	}

	const href = item.boardId ? `/projetos/${item.boardId}/quadro` : null;
	const target = item.taskTitle ?? item.boardTitle;
	if (action === 'created') {
		return { verb: 'criou a Tarefa', target, targetHref: href, isDelivery: false };
	}
	if (action === 'deleted') {
		return { verb: 'removeu a Tarefa', target, targetHref: href, isDelivery: false };
	}
	if (isDeliveryDetail(item.detail)) {
		return { verb: 'concluiu a Tarefa', target, targetHref: href, isDelivery: true };
	}
	return { verb: 'moveu a Tarefa', target, targetHref: href, isDelivery: false };
}

export function parseActivityFeed(payload: unknown): ActivityItem[] | null {
	const record = asRecord(payload);
	if (!record || !Array.isArray(record.items)) return null;

	const items: ActivityItem[] = [];
	for (const raw of record.items) {
		const item = asRecord(raw);
		if (!item || typeof item.id !== 'string') continue;
		if (!SOURCES.includes(item.source as ActivitySource)) continue;
		if (typeof item.created_at !== 'string') continue;
		if (Number.isNaN(new Date(item.created_at).getTime())) continue;

		const source = item.source as ActivitySource;
		const action = asString(item.action) ?? 'updated';
		const boardId = asString(item.board_id);
		const boardTitle = asString(item.board_title);
		const taskId = asString(item.task_id);
		const taskTitle = asString(item.task_title);
		const detail = asString(item.detail);
		const durationSeconds =
			typeof item.duration_seconds === 'number' && Number.isFinite(item.duration_seconds)
				? item.duration_seconds
				: null;
		const phrase = describeItem(source, action, {
			boardId,
			taskId,
			taskTitle,
			boardTitle,
			detail
		});

		items.push({
			id: item.id,
			source,
			sourceLabel: SOURCE_META[source].label,
			sourceTone: SOURCE_META[source].tone,
			verb: phrase.verb,
			actorName: actorLabel(parseActor(item.actor)),
			target: phrase.target,
			targetHref: phrase.targetHref,
			boardId,
			boardTitle,
			taskTitle,
			detail,
			durationSeconds,
			isDelivery: phrase.isDelivery,
			createdAt: item.created_at
		});
	}

	return items.sort(
		(left, right) => new Date(right.createdAt).getTime() - new Date(left.createdAt).getTime()
	);
}

/** Duração no formato curto em PT-BR (0min, 45min, 1h, 1h 30min). */
export function formatDuration(totalSeconds: number): string {
	const safe = Math.max(0, Math.floor(totalSeconds));
	const hours = Math.floor(safe / 3600);
	const minutes = Math.floor((safe % 3600) / 60);
	if (hours === 0) return `${minutes}min`;
	if (minutes === 0) return `${hours}h`;
	return `${hours}h ${minutes}min`;
}

/** Tempo relativo curto em PT-BR ("agora mesmo", "há 10min", "há 2h", "há 3d"). */
export function formatRelativeTime(value: string, now: number = Date.now()): string {
	const timestamp = new Date(value).getTime();
	if (Number.isNaN(timestamp)) return '';
	const diffSeconds = Math.max(0, Math.floor((now - timestamp) / 1000));
	if (diffSeconds < 60) return 'agora mesmo';
	const minutes = Math.floor(diffSeconds / 60);
	if (minutes < 60) return `há ${minutes}min`;
	const hours = Math.floor(minutes / 60);
	if (hours < 24) return `há ${hours}h`;
	return `há ${Math.floor(hours / 24)}d`;
}
