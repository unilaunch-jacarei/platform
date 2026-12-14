import {
	PRIORITY_OPTIONS,
	type HomeColumn,
	type HomePriority,
	type HomeTask,
	type TaskArea,
	type TaskTechnology
} from './boards.ts';

export const BOARD_FILTER_KEYS = ['q', 'resp', 'area', 'tec', 'prio'] as const;

export type BoardFilters = {
	q: string;
	resp: string;
	area: string[];
	tec: string[];
	prio: HomePriority[];
};

export function emptyBoardFilters(): BoardFilters {
	return { q: '', resp: '', area: [], tec: [], prio: [] };
}

/** Remove acentos e caixa para comparar título, descrição e busca. */
export function normalizeSearchText(value: string): string {
	return value
		.trim()
		.normalize('NFD')
		.replace(/\p{Diacritic}/gu, '')
		.toLocaleLowerCase('pt-BR');
}

function matchesResponsible(
	assigneeId: string | null,
	responsavel: string,
	userId: string | null
): boolean {
	if (!responsavel) return true;
	if (responsavel === 'me') return userId !== null && assigneeId === userId;
	if (responsavel === 'none') return assigneeId === null;
	return assigneeId === responsavel;
}

type FilterableTask = Pick<
	HomeTask,
	'title' | 'description' | 'assignee_id' | 'priority' | 'area' | 'technologies'
>;

export function taskMatchesBoardFilters(
	task: FilterableTask,
	filters: BoardFilters,
	userId: string | null
): boolean {
	const query = normalizeSearchText(filters.q.trim());
	if (query) {
		const text = normalizeSearchText(`${task.title} ${task.description ?? ''}`);
		if (!text.includes(query)) return false;
	}
	if (!matchesResponsible(task.assignee_id, filters.resp, userId)) return false;
	if (filters.area.length > 0 && (!task.area || !filters.area.includes(task.area.id))) {
		return false;
	}
	if (
		filters.tec.length > 0 &&
		!task.technologies.some((technology) => filters.tec.includes(technology.id))
	) {
		return false;
	}
	if (filters.prio.length > 0 && !filters.prio.includes(task.priority)) return false;
	return true;
}

/** Aplica os filtros sobre as colunas sem alterar as originais. */
export function filterBoardColumns(
	columns: readonly HomeColumn[],
	filters: BoardFilters,
	userId: string | null
): HomeColumn[] {
	return columns.map((column) => ({
		...column,
		tasks: column.tasks.filter((task) => taskMatchesBoardFilters(task, filters, userId))
	}));
}

export function countBoardTasks(columns: readonly HomeColumn[]): number {
	return columns.reduce((total, column) => total + column.tasks.length, 0);
}

export type BoardFilterOptions = {
	areas: TaskArea[];
	technologies: TaskTechnology[];
};

/** Lista as classificações presentes no quadro para alimentar os filtros. */
export function boardFilterOptions(columns: readonly HomeColumn[]): BoardFilterOptions {
	const areas = new Map<string, TaskArea>();
	const technologies = new Map<string, TaskTechnology>();
	for (const column of columns) {
		for (const task of column.tasks) {
			if (task.area) areas.set(task.area.id, task.area);
			for (const technology of task.technologies) {
				technologies.set(technology.id, technology);
			}
		}
	}
	const porNome = (left: { name: string }, right: { name: string }) =>
		left.name.localeCompare(right.name, 'pt-BR');
	return {
		areas: [...areas.values()].sort(porNome),
		technologies: [...technologies.values()].sort(porNome)
	};
}

export function hasActiveBoardFilters(filters: BoardFilters): boolean {
	return activeBoardFilterCount(filters) > 0;
}

export function activeBoardFilterCount(filters: BoardFilters): number {
	let total = 0;
	if (filters.q.trim()) total += 1;
	if (filters.resp) total += 1;
	if (filters.area.length > 0) total += 1;
	if (filters.tec.length > 0) total += 1;
	if (filters.prio.length > 0) total += 1;
	return total;
}

export function isBoardFilterEmpty(
	columns: readonly HomeColumn[],
	filters: BoardFilters
): boolean {
	return hasActiveBoardFilters(filters) && countBoardTasks(columns) === 0;
}

function uniqueList(values: string[]): string[] {
	return [...new Set(values.map((value) => value.trim()).filter(Boolean))];
}

function isPriority(value: string): value is HomePriority {
	return PRIORITY_OPTIONS.some((option) => option.value === value);
}

function parseList(params: URLSearchParams, key: string): string[] {
	return uniqueList(params.getAll(key).flatMap((value) => value.split(',')));
}

/** Lê os filtros do quadro da URL, ignorando parâmetros e valores inválidos. */
export function parseBoardFilters(search: string | URLSearchParams): BoardFilters {
	const params =
		typeof search === 'string'
			? new URLSearchParams(search.startsWith('?') ? search.slice(1) : search)
			: search;

	const rawResp = (params.get('resp') ?? '').trim();
	const respLower = rawResp.toLocaleLowerCase('pt-BR');
	let resp = '';
	if (rawResp && respLower !== 'all') {
		resp = respLower === 'me' || respLower === 'none' ? respLower : rawResp;
	}

	return {
		q: (params.get('q') ?? '').trim(),
		resp,
		area: parseList(params, 'area'),
		tec: parseList(params, 'tec'),
		prio: parseList(params, 'prio').filter(isPriority)
	};
}

/** Serializa apenas os filtros ativos, em ordem estável. */
export function boardFiltersQuery(filters: BoardFilters): string {
	const params = new URLSearchParams();
	const q = filters.q.trim();
	if (q) params.set('q', q);
	const resp = filters.resp.trim();
	if (resp && resp.toLocaleLowerCase('pt-BR') !== 'all') params.set('resp', resp);
	for (const id of uniqueList(filters.area)) params.append('area', id);
	for (const id of uniqueList(filters.tec)) params.append('tec', id);
	for (const priority of [...new Set(filters.prio)].filter(isPriority)) {
		params.append('prio', priority);
	}
	return params.toString();
}

/** Atualiza a URL atual preservando quadro e tarefa e trocando só os filtros. */
export function boardHrefWithFilters(currentHref: string, filters: BoardFilters): string {
	const absolute = /^[a-z][a-z\d+.-]*:\/\//i.test(currentHref);
	const url = new URL(currentHref, 'http://unilaunch.local');
	for (const key of BOARD_FILTER_KEYS) url.searchParams.delete(key);
	const next = new URLSearchParams(boardFiltersQuery(filters));
	for (const [key, value] of next) url.searchParams.append(key, value);
	return absolute ? url.toString() : `${url.pathname}${url.search}${url.hash}`;
}
