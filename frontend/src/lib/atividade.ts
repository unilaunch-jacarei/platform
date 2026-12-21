import { isPapelConta, type PapelConta } from './papel-conta.ts';

/**
 * Feed de Atividade (GLOSSARY): linha do tempo de sinais reais dos Projetos
 * de um participante — entregas e movimentações de Tarefas, Ponto e tempo do
 * Companion. O Ponto e o Companion nunca são somados (ADR 0001); cada sinal
 * mantém a sua fonte rotulada.
 */

export type ActivitySource = 'projeto' | 'ponto' | 'companion';

export type ActivityTab = 'tudo' | 'seguindo' | 'publicacoes' | 'entregas' | 'salvos';

export type ActivityActor = {
	id: string;
	nome: string | null;
	email: string | null;
	papelConta: PapelConta | null;
};

export type ActivityTone = 'neutral' | 'brand' | 'success' | 'info';

export type ActivityItem = {
	id: string;
	source: ActivitySource;
	action: string;
	sourceLabel: string;
	sourceTone: ActivityTone;
	/** Verbo da frase: "{ator} {verbo} {alvo}". */
	verb: string;
	actorId: string | null;
	actorName: string;
	actorRole: PapelConta | null;
	/** Alvo clicável (Tarefa, Projeto). */
	target: string | null;
	targetHref: string | null;
	boardId: string | null;
	boardTitle: string | null;
	taskId: string | null;
	taskTitle: string | null;
	detail: string | null;
	durationSeconds: number | null;
	isDelivery: boolean;
	createdAt: string;
};

export type ActivityBurstEntry = {
	kind: 'burst';
	id: string;
	actorId: string | null;
	actorName: string;
	actorRole: PapelConta | null;
	boardId: string | null;
	boardTitle: string | null;
	source: ActivitySource;
	sourceLabel: string;
	sourceTone: ActivityTone;
	action: string;
	verb: string;
	count: number;
	latestAt: string;
	items: ActivityItem[];
};

export type ActivitySingleEntry = {
	kind: 'single';
	id: string;
	item: ActivityItem;
};

export type ActivityFeedEntry = ActivitySingleEntry | ActivityBurstEntry;

export const DEFAULT_BURST_WINDOW_MINUTES = 30;

const SOURCES: ActivitySource[] = ['projeto', 'ponto', 'companion'];

const TABS: ActivityTab[] = ['tudo', 'seguindo', 'publicacoes', 'entregas', 'salvos'];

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
		email: asString(actor.email),
		papelConta: isPapelConta(actor.papel_conta) ? actor.papel_conta : null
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

/**
 * Monta o deep-link para um item de Atividade. Quando houver `taskId` em sinais
 * de `projeto` ou `companion`, preserva `?tarefa={id}` para abrir o drawer.
 */
export function activityTargetHref(item: {
	source: ActivitySource;
	boardId: string | null;
	taskId: string | null;
}): string | null {
	if (!item.boardId) return null;
	if (item.source === 'ponto') return `/projetos/${item.boardId}`;
	if (item.taskId) {
		return `/projetos/${item.boardId}/quadro?tarefa=${encodeURIComponent(item.taskId)}`;
	}
	return `/projetos/${item.boardId}/quadro`;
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
	const href = activityTargetHref({ source, boardId: item.boardId, taskId: item.taskId });

	if (source === 'ponto') {
		return {
			verb: 'registrou Ponto no Projeto',
			target: item.boardTitle,
			targetHref: href,
			isDelivery: false
		};
	}
	if (source === 'companion') {
		return {
			verb: 'trabalhou na Tarefa',
			target: item.taskTitle ?? item.boardTitle,
			targetHref: href,
			isDelivery: false
		};
	}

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
		const actor = parseActor(item.actor);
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
			action,
			sourceLabel: SOURCE_META[source].label,
			sourceTone: SOURCE_META[source].tone,
			verb: phrase.verb,
			actorId: actor?.id ?? null,
			actorName: actorLabel(actor),
			actorRole: actor?.papelConta ?? null,
			target: phrase.target,
			targetHref: phrase.targetHref,
			boardId,
			boardTitle,
			taskId,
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

/** Normaliza o parâmetro `?aba=` da URL para uma aba válida do Feed. */
export function parseActivityTab(value: string | null | undefined): ActivityTab {
	if (typeof value === 'string' && TABS.includes(value as ActivityTab)) {
		return value as ActivityTab;
	}
	return 'tudo';
}

/**
 * Filtra os itens de Atividade conforme a aba ativa:
 * - `tudo`: todos os sinais visíveis.
 * - `seguindo`: sinais de participantes que eu sigo (exclui o próprio usuário).
 * - `entregas`: apenas conclusões de Tarefa.
 * - `publicacoes` / `salvos`: abas de publicações sociais, sem sinais automáticos.
 */
export function filterAtividadeByTab(
	items: ActivityItem[],
	tab: ActivityTab,
	followingIds: ReadonlySet<string> | readonly string[],
	currentUserId: string | null = null
): ActivityItem[] {
	if (tab === 'tudo') return items;
	if (tab === 'entregas') return items.filter((item) => item.isDelivery);
	if (tab === 'publicacoes' || tab === 'salvos') return [];

	const following = followingIds instanceof Set ? followingIds : new Set(followingIds);
	if (following.size === 0) return [];
	return items.filter(
		(item) =>
			item.actorId !== null &&
			item.actorId !== currentUserId &&
			following.has(item.actorId)
	);
}

function burstKey(item: ActivityItem): string {
	const actor = item.actorId ?? item.actorName;
	const board = item.boardId ?? item.boardTitle ?? '';
	return `${actor}|${board}|${item.source}|${item.verb}`;
}

/**
 * Condensa sinais repetidos do mesmo autor no mesmo Projeto (mesma fonte e verbo)
 * dentro de uma janela curta de minutos em blocos expansíveis.
 */
export function groupAtividadeBursts(
	items: ActivityItem[],
	windowMinutes: number = DEFAULT_BURST_WINDOW_MINUTES
): ActivityFeedEntry[] {
	if (items.length === 0) return [];
	const windowMs = Math.max(1, windowMinutes) * 60_000;
	const sorted = [...items].sort(
		(left, right) => new Date(right.createdAt).getTime() - new Date(left.createdAt).getTime()
	);

	const groups: { key: string; anchorMs: number; items: ActivityItem[] }[] = [];
	for (const item of sorted) {
		const key = burstKey(item);
		const timestamp = new Date(item.createdAt).getTime();
		const last = groups[groups.length - 1];
		if (last && last.key === key && last.anchorMs - timestamp <= windowMs) {
			last.items.push(item);
		} else {
			groups.push({ key, anchorMs: timestamp, items: [item] });
		}
	}

	return groups.map((group) => {
		const first = group.items[0];
		if (group.items.length === 1) {
			return { kind: 'single', id: first.id, item: first };
		}
		return {
			kind: 'burst',
			id: `burst:${first.id}`,
			actorId: first.actorId,
			actorName: first.actorName,
			actorRole: first.actorRole,
			boardId: first.boardId,
			boardTitle: first.boardTitle,
			source: first.source,
			sourceLabel: first.sourceLabel,
			sourceTone: first.sourceTone,
			action: first.action,
			verb: first.verb,
			count: group.items.length,
			latestAt: first.createdAt,
			items: group.items
		};
	});
}

/** Frase resumida de um bloco em rajada (ex.: "criou 6 Tarefas"). */
export function burstSummaryVerb(entry: ActivityBurstEntry): string {
	if (entry.source === 'ponto') return `registrou Ponto ${entry.count} vezes`;
	if (entry.source === 'companion') return `trabalhou em ${entry.count} sessões`;
	if (entry.action === 'created') return `criou ${entry.count} Tarefas`;
	if (entry.action === 'deleted') return `removeu ${entry.count} Tarefas`;
	if (entry.items[0]?.isDelivery) return `concluiu ${entry.count} Tarefas`;
	return `moveu ${entry.count} Tarefas`;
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
