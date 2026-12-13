import {
	parseColumnStatus,
	parsePriority,
	type HomeColumnStatus,
	type HomePriority
} from './boards.ts';
import { asRecord } from './json.ts';
import { parseImagemDePerfil, type ImagemDePerfil } from './perfil.ts';

export type TaskAssignee = {
	id: string;
	nome: string | null;
	email: string;
	imagem: ImagemDePerfil | null;
};

export type TaskColumnRef = {
	id: string;
	name: string;
	status: HomeColumnStatus;
};

export type TaskDetail = {
	id: string;
	title: string;
	description: string | null;
	description_html: string | null;
	column: TaskColumnRef;
	assignee: TaskAssignee | null;
	priority: HomePriority;
	due_date: string | null;
	position: number;
	created_at: string | null;
	updated_at: string | null;
	completed_at: string | null;
};

function asText(value: unknown): string | null {
	return typeof value === 'string' && value.trim() ? value : null;
}

function asDate(value: unknown): string | null {
	if (typeof value !== 'string' || !value) return null;
	return Number.isNaN(new Date(value).getTime()) ? null : value;
}

function parseAssignee(payload: unknown): TaskAssignee | null {
	const assignee = asRecord(payload);
	if (!assignee || typeof assignee.id !== 'string' || typeof assignee.email !== 'string') {
		return null;
	}

	return {
		id: assignee.id,
		nome: typeof assignee.nome === 'string' ? assignee.nome : null,
		email: assignee.email,
		imagem: parseImagemDePerfil(assignee.imagem)
	};
}

/** Lê a resposta de `GET /api/v1/boards/tasks/{id}`; payload inválido vira null. */
export function parseTaskDetail(payload: unknown): TaskDetail | null {
	const task = asRecord(payload);
	if (!task || typeof task.id !== 'string' || typeof task.title !== 'string') return null;

	const column = asRecord(task.column);
	if (!column || typeof column.id !== 'string' || typeof column.name !== 'string') return null;

	return {
		id: task.id,
		title: task.title,
		description: asText(task.description),
		description_html: asText(task.description_html),
		column: {
			id: column.id,
			name: column.name,
			status: parseColumnStatus(column.status, column.name)
		},
		assignee: parseAssignee(task.assignee),
		priority: parsePriority(task.priority),
		due_date: asDate(task.due_date),
		position: typeof task.position === 'number' ? task.position : 0,
		created_at: asDate(task.created_at),
		updated_at: asDate(task.updated_at),
		completed_at: asDate(task.completed_at)
	};
}

/** Tarefa devolvida por uma escrita (PATCH): campos do cartão e datas do detalhe. */
export type TaskMutation = {
	id: string;
	column_id: string;
	title: string;
	description: string | null;
	assignee_id: string | null;
	priority: HomePriority;
	due_date: string | null;
	position: number;
	created_at: string | null;
	updated_at: string | null;
	completed_at: string | null;
};

/** Lê a resposta de `PATCH /api/v1/boards/tasks/{id}`. */
export function parseTaskMutation(payload: unknown): TaskMutation | null {
	const task = asRecord(payload);
	if (
		!task ||
		typeof task.id !== 'string' ||
		typeof task.column_id !== 'string' ||
		typeof task.title !== 'string'
	) {
		return null;
	}

	return {
		id: task.id,
		column_id: task.column_id,
		title: task.title,
		description: asText(task.description),
		assignee_id: typeof task.assignee_id === 'string' ? task.assignee_id : null,
		priority: parsePriority(task.priority),
		due_date: asDate(task.due_date),
		position: typeof task.position === 'number' ? task.position : 0,
		created_at: asDate(task.created_at),
		updated_at: asDate(task.updated_at),
		completed_at: asDate(task.completed_at)
	};
}

function toDate(value: string | null): Date | null {
	if (!value) return null;
	const parsed = new Date(value);
	return Number.isNaN(parsed.getTime()) ? null : parsed;
}

export function formatTaskDate(value: string | null): string | null {
	const date = toDate(value);
	if (!date) return null;
	return date.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

export function formatTaskDateTime(value: string | null): string | null {
	const date = toDate(value);
	if (!date) return null;
	const day = formatTaskDate(value);
	const time = date.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
	return `${day} às ${time}`;
}
