import { asDate, asRecord } from './json.ts';
import { parseImagemDePerfil, type ImagemDePerfil } from './perfil.ts';

export type HomePriority = 'low' | 'medium' | 'high' | 'urgent';
export const HOME_COLUMN_STATUSES = [
	'backlog',
	'refinement',
	'todo',
	'in_progress',
	'ready_for_testing',
	'testing',
	'done'
] as const;
export type HomeColumnStatus = (typeof HOME_COLUMN_STATUSES)[number];

export type TaskArea = {
	id: string;
	name: string;
};

export type TaskTechnology = {
	id: string;
	name: string;
};

export type HomeTask = {
	id: string;
	column_id: string;
	title: string;
	description: string | null;
	assignee_id: string | null;
	priority: HomePriority;
	due_date: string | null;
	position: number;
	moved_at: string | null;
	area: TaskArea | null;
	technologies: TaskTechnology[];
};

export type HomeColumn = {
	id: string;
	name: string;
	status: HomeColumnStatus;
	position: number;
	tasks: HomeTask[];
};

export type HomeMember = {
	id: string;
	user_id: string;
	role: 'owner' | 'admin' | 'member' | 'viewer';
	email: string;
	nome: string | null;
	imagem: ImagemDePerfil | null;
};

export type HomeBoard = {
	id: string;
	title: string;
	description: string | null;
	owner_id: string;
	columns: HomeColumn[];
	members: HomeMember[];
};

export const PRIORITY_LABELS: Record<HomePriority, string> = {
	low: 'Baixa',
	medium: 'Média',
	high: 'Alta',
	urgent: 'Urgente'
};

export const PRIORITY_OPTIONS: readonly { value: HomePriority; label: string }[] = [
	{ value: 'low', label: PRIORITY_LABELS.low },
	{ value: 'medium', label: PRIORITY_LABELS.medium },
	{ value: 'high', label: PRIORITY_LABELS.high },
	{ value: 'urgent', label: PRIORITY_LABELS.urgent }
];

const PRIORITIES: HomePriority[] = ['low', 'medium', 'high', 'urgent'];
const MEMBER_ROLES = ['owner', 'admin', 'member', 'viewer'] as const;

function inferColumnStatus(name: string): HomeColumnStatus {
	const normalized = name.toLocaleLowerCase('pt-BR');
	if (
		normalized.includes('conclu') ||
		normalized.includes('finaliz') ||
		normalized.includes('done')
	) {
		return 'done';
	}
	if (
		normalized.includes('pronto') ||
		normalized.includes('ready') ||
		normalized.includes('review') ||
		normalized.includes('revis')
	) {
		return 'ready_for_testing';
	}
	if (normalized.includes('refin')) return 'refinement';
	if (normalized.includes('teste') || normalized.includes('test') || normalized === 'qa') {
		return 'testing';
	}
	if (normalized.includes('backlog')) return 'backlog';
	if (
		normalized.includes('andamento') ||
		normalized.includes('progress') ||
		normalized.includes('doing')
	) {
		return 'in_progress';
	}
	return 'todo';
}

function parseTask(payload: unknown): HomeTask | null {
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
		description: typeof task.description === 'string' ? task.description : null,
		assignee_id: typeof task.assignee_id === 'string' ? task.assignee_id : null,
		priority: parsePriority(task.priority),
		due_date: typeof task.due_date === 'string' ? task.due_date : null,
		position: typeof task.position === 'number' ? task.position : 0,
		moved_at: parseMovedAt(task.moved_at),
		area: parseArea(task.area),
		technologies: parseTechnologies(task.technologies)
	};
}

/** Lê a Área da Tarefa; identidade ou nome ausente vira `null`. */
export function parseArea(payload: unknown): TaskArea | null {
	const area = asRecord(payload);
	if (!area || typeof area.id !== 'string' || typeof area.name !== 'string') return null;
	return { id: area.id, name: area.name };
}

/** Lê a lista de Tecnologias da Tarefa, descartando itens inválidos. */
export function parseTechnologies(payload: unknown): TaskTechnology[] {
	if (!Array.isArray(payload)) return [];
	return payload.flatMap((item) => {
		const technology = asRecord(item);
		if (!technology || typeof technology.id !== 'string' || typeof technology.name !== 'string') {
			return [];
		}
		return [{ id: technology.id, name: technology.name }];
	});
}

export type TaskCardChip = {
	area: string | null;
	technologies: string[];
	extra: number;
	label: string;
};

/** Resume a classificação exibida no cartão: Área, até duas Tecnologias e o excedente. */
export function taskChip(task: Pick<HomeTask, 'area' | 'technologies'>): TaskCardChip | null {
	if (!task.area && task.technologies.length === 0) return null;
	const technologies = task.technologies.slice(0, 2).map((technology) => technology.name);
	const extra = Math.max(task.technologies.length - technologies.length, 0);
	const parts: string[] = [];
	if (task.area) parts.push(`Área: ${task.area.name}`);
	if (technologies.length) {
		const suffix = extra ? ` e mais ${extra}` : '';
		parts.push(`Tecnologias: ${technologies.join(', ')}${suffix}`);
	}
	return {
		area: task.area?.name ?? null,
		technologies,
		extra,
		label: parts.join('; ')
	};
}

function parseColumn(payload: unknown): HomeColumn | null {
	const column = asRecord(payload);
	if (!column || typeof column.id !== 'string' || typeof column.name !== 'string') {
		return null;
	}

	const tasks = Array.isArray(column.tasks)
		? column.tasks.flatMap((item) => {
				const task = parseTask(item);
				return task ? [task] : [];
			})
		: [];

	const status = parseColumnStatus(column.status, column.name);

	return {
		id: column.id,
		name: column.name,
		status,
		position: typeof column.position === 'number' ? column.position : 0,
		tasks: tasks.sort((left, right) => left.position - right.position)
	};
}

export function parseBoard(payload: unknown): HomeBoard | null {
	const board = asRecord(payload);
	if (!board || typeof board.id !== 'string' || typeof board.title !== 'string') {
		return null;
	}

	const columns = Array.isArray(board.columns)
		? board.columns.flatMap((item) => {
				const column = parseColumn(item);
				return column ? [column] : [];
			})
		: [];

	const members = Array.isArray(board.members)
		? board.members.flatMap((item) => {
				const member = asRecord(item);
				const user = asRecord(member?.user);
				if (
					!member ||
					!user ||
					typeof member.id !== 'string' ||
					typeof member.user_id !== 'string' ||
					typeof user.email !== 'string' ||
					!MEMBER_ROLES.includes(member.role as (typeof MEMBER_ROLES)[number])
				) {
					return [];
				}
				return [
					{
						id: member.id,
						user_id: member.user_id,
						role: member.role as HomeMember['role'],
						email: user.email,
						nome: typeof user.nome === 'string' ? user.nome : null,
						imagem: parseImagemDePerfil(user.imagem)
					}
				];
			})
		: [];

	return {
		id: board.id,
		title: board.title,
		description: typeof board.description === 'string' ? board.description : null,
		owner_id: typeof board.owner_id === 'string' ? board.owner_id : '',
		columns: columns.sort((left, right) => left.position - right.position),
		members
	};
}

/** Dono ou membro (não viewer) pode publicar no feed do projeto. */
export function canPublishInProject(board: HomeBoard, userId: string): boolean {
	if (!userId) return false;
	if (board.owner_id === userId) return true;
	return board.members.some((member) => member.user_id === userId && member.role !== 'viewer');
}

export function parsePriority(value: unknown): HomePriority {
	return PRIORITIES.includes(value as HomePriority) ? (value as HomePriority) : 'medium';
}

/** Aceita o status do backend e, sem ele, deduz pelo nome da coluna. */
export function parseColumnStatus(value: unknown, name = ''): HomeColumnStatus {
	return (HOME_COLUMN_STATUSES as readonly unknown[]).includes(value)
		? (value as HomeColumnStatus)
		: inferColumnStatus(name);
}

/** Lê a última movimentação em ISO; ausência ou data malformada vira `null`. */
export function parseMovedAt(value: unknown): string | null {
	return asDate(value);
}

export function boardProgress(columns: readonly HomeColumn[]): number {
	let totalTasks = 0;
	let completedTasks = 0;
	for (const column of columns) {
		totalTasks += column.tasks.length;
		if (column.status === 'done') completedTasks += column.tasks.length;
	}
	return totalTasks ? Math.round((completedTasks / totalTasks) * 100) : 0;
}

export function resolveDeepLinkTask(
	board: HomeBoard | null,
	taskId: string | null | undefined
): string | null {
	if (!board || !taskId) return null;
	const encontrada = board.columns.some((column) =>
		column.tasks.some((task) => task.id === taskId)
	);
	return encontrada ? taskId : null;
}
