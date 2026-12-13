import { asRecord } from './json.ts';

/** Origem do item na **Atividade da tarefa**: mudança de auditoria ou Comentário de tarefa. */
export type TaskActivityKind = 'change' | 'comment';

export type TaskActivityActor = {
	id: string;
	nome: string;
	email: string;
};

/** Item da **Atividade da tarefa** como o servidor devolve: ator, descrição e instante. */
export type TaskActivityItem = {
	id: string;
	kind: TaskActivityKind;
	action: string | null;
	description: string;
	actor: TaskActivityActor | null;
	created_at: string;
};

export type TaskActivityPage = {
	items: TaskActivityItem[];
	next_cursor: string | null;
	has_more: boolean;
};

const EMPTY_PAGE: TaskActivityPage = { items: [], next_cursor: null, has_more: false };

function asInstant(value: unknown): string | null {
	if (typeof value !== 'string' || !value) return null;
	return Number.isNaN(new Date(value).getTime()) ? null : value;
}

function parseActor(value: unknown): TaskActivityActor | null {
	const actor = asRecord(value);
	if (!actor || typeof actor.id !== 'string') return null;
	return {
		id: actor.id,
		nome: typeof actor.nome === 'string' ? actor.nome : '',
		email: typeof actor.email === 'string' ? actor.email : ''
	};
}

/** Lê um item da Atividade; payload inválido vira null para a lista descartar. */
export function parseTaskActivityItem(value: unknown): TaskActivityItem | null {
	const item = asRecord(value);
	if (!item || typeof item.id !== 'string') return null;
	if (item.kind !== 'change' && item.kind !== 'comment') return null;

	const description = typeof item.description === 'string' ? item.description.trim() : '';
	if (!description) return null;

	const createdAt = asInstant(item.created_at);
	if (!createdAt) return null;

	return {
		id: item.id,
		kind: item.kind,
		action: typeof item.action === 'string' && item.action ? item.action : null,
		description,
		actor: parseActor(item.actor),
		created_at: createdAt
	};
}

/** Lê a resposta de `GET /api/v1/boards/tasks/{id}/activity`. */
export function parseTaskActivityPage(value: unknown): TaskActivityPage {
	const page = asRecord(value);
	if (!page || !Array.isArray(page.items)) return EMPTY_PAGE;

	const items = page.items.flatMap((entry) => {
		const item = parseTaskActivityItem(entry);
		return item ? [item] : [];
	});
	const nextCursor =
		typeof page.next_cursor === 'string' && page.next_cursor ? page.next_cursor : null;

	return {
		items,
		next_cursor: nextCursor,
		has_more: page.has_more === true && nextCursor !== null
	};
}

/** Acrescenta a página seguinte sem repetir itens que já estão na timeline. */
export function appendTaskActivity(
	current: TaskActivityItem[],
	next: TaskActivityItem[]
): TaskActivityItem[] {
	if (!next.length) return current;

	const known = new Set(current.map((item) => item.id));
	const additions: TaskActivityItem[] = [];
	for (const item of next) {
		if (known.has(item.id)) continue;
		known.add(item.id);
		additions.push(item);
	}

	return additions.length ? [...current, ...additions] : current;
}
