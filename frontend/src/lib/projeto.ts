import { boardProgress, parseBoard, type HomeBoard } from './boards.ts';

/**
 * Modelo resumido de um Projeto para o shell (rail, rail direito, página do
 * Projeto). Reaproveita `parseBoard` para colunas/tarefas e acrescenta os
 * membros com rótulo canônico ("Membro do Projeto", não "usuário").
 */

export type ProjectMemberRole = 'owner' | 'admin' | 'member' | 'viewer';

export type ProjectMember = {
	id: string;
	userId: string;
	role: ProjectMemberRole;
	label: string;
	email: string;
};

export type ProjetoResumo = {
	id: string;
	title: string;
	description: string | null;
	ownerId: string;
	progress: number;
	taskCount: number;
	doneCount: number;
	state: string | null;
	columns: HomeBoard['columns'];
	members: ProjectMember[];
};

/**
 * Papel do participante informado neste Projeto (owner → owner). Função livre
 * (não método do objeto) para que `ProjetoResumo` continue serializável nos
 * dados de `load` do SvelteKit.
 */
export function roleForProjeto(
	projeto: ProjetoResumo,
	userId: string | null
): ProjectMemberRole | null {
	if (!userId) return null;
	if (projeto.ownerId && projeto.ownerId === userId) return 'owner';
	return projeto.members.find((member) => member.userId === userId)?.role ?? null;
}

export type ProjetoOption = { id: string; title: string };

const ROLE_LABELS: Record<ProjectMemberRole, string> = {
	owner: 'Gerente',
	admin: 'Gerente',
	member: 'Desenvolvedor',
	viewer: 'Cliente'
};

/** Papel por Projeto → termo canônico do glossário. */
export function projectMemberRoleLabel(role: ProjectMemberRole): string {
	return ROLE_LABELS[role] ?? 'Membro do Projeto';
}

/** Nome exibido de um Membro do Projeto (nome → e-mail → rótulo genérico). */
export function projectMemberLabel(
	nome: string | null | undefined,
	email: string | null | undefined,
	fallback: string | null
): string {
	if (nome && nome.trim()) return nome.trim();
	if (email && email.trim()) return email.trim();
	return fallback ?? 'Membro do Projeto';
}

export function parseProjetoResumo(payload: unknown): ProjetoResumo | null {
	const board = parseBoard(payload);
	if (!board) return null;
	const record = payload as Record<string, unknown>;
	const state = typeof record.estado === 'string' ? record.estado : null;

	let taskCount = 0;
	let doneCount = 0;
	for (const column of board.columns) {
		taskCount += column.tasks.length;
		if (column.status === 'done') doneCount += column.tasks.length;
	}

	const members: ProjectMember[] = board.members.map((member) => ({
		id: member.id,
		userId: member.user_id,
		role: member.role,
		label: projectMemberLabel(member.nome, member.email, null),
		email: member.email
	}));

	const ownerId = board.owner_id || members.find((member) => member.role === 'owner')?.userId || '';

	return {
		id: board.id,
		title: board.title,
		description: board.description,
		ownerId,
		progress: boardProgress(board.columns),
		taskCount,
		doneCount,
		state,
		columns: board.columns,
		members
	};
}

export function parseProjetosResumo(payload: unknown): ProjetoResumo[] {
	if (!Array.isArray(payload)) return [];
	const projetos: ProjetoResumo[] = [];
	for (const item of payload) {
		const projeto = parseProjetoResumo(item);
		if (projeto) projetos.push(projeto);
	}
	return projetos;
}

/** Lista leve (id + título) para o rail esquerdo. */
export function parseProjetosOptions(payload: unknown): ProjetoOption[] {
	if (!Array.isArray(payload)) return [];
	const options: ProjetoOption[] = [];
	for (const item of payload) {
		if (!item || typeof item !== 'object') continue;
		const record = item as Record<string, unknown>;
		if (typeof record.id !== 'string' || typeof record.title !== 'string') continue;
		options.push({ id: record.id, title: record.title });
	}
	return options;
}

const CICLO: Record<string, { label: string; tone: 'neutral' | 'brand' | 'success' | 'warning' }> = {
	contratando: { label: 'Contratando', tone: 'warning' },
	em_andamento: { label: 'Em andamento', tone: 'brand' },
	concluido: { label: 'Concluído', tone: 'success' }
};

/** Estado do Projeto → rótulo + tom (pronto para `Chip`). */
export function formatCicloJornada(state: string | null | undefined): {
	label: string;
	tone: 'neutral' | 'brand' | 'success' | 'warning';
} {
	if (state && CICLO[state]) return CICLO[state];
	return { label: 'Em andamento', tone: 'brand' };
}
