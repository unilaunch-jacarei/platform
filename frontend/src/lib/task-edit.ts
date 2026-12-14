import type { HomeColumn, HomePriority, TaskTechnology } from './boards.ts';
import type { TaskDetail, TaskMutation } from './task-detail.ts';

export const MAX_TASK_TITLE = 255;
export const MAX_TASK_DESCRIPTION = 20000;
export const MAX_TASK_TECHNOLOGIES = 10;
export const TASK_TECHNOLOGIES_LIMIT_MESSAGE = `Selecione no máximo ${MAX_TASK_TECHNOLOGIES} tecnologias.`;

const DATE_INPUT_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

export type TaskFormValues = {
	title: string;
	description: string;
	assignee_id: string;
	priority: HomePriority;
	due_date: string;
	column_id: string;
	area_id: string;
	technology_ids: string[];
};

export type TaskFormErrors = Partial<Record<keyof TaskFormValues, string>>;

export type TaskPatch = {
	title: string;
	description: string | null;
	assignee_id: string | null;
	priority: HomePriority;
	due_date: string | null;
	column_id: string;
	area_id: string | null;
	technology_ids: string[];
};

/** Converte o instante do prazo no valor do campo de data (`AAAA-MM-DD`). */
export function taskDueDateInput(value: string | null): string {
	return value && DATE_INPUT_PATTERN.test(value.slice(0, 10)) ? value.slice(0, 10) : '';
}

export function taskFormFromDetail(detail: TaskDetail): TaskFormValues {
	return {
		title: detail.title,
		description: detail.description ?? '',
		assignee_id: detail.assignee?.id ?? '',
		priority: detail.priority,
		due_date: taskDueDateInput(detail.due_date),
		column_id: detail.column.id,
		area_id: detail.area?.id ?? '',
		technology_ids: detail.technologies.map((technology) => technology.id)
	};
}

function isValidDateInput(value: string): boolean {
	if (!DATE_INPUT_PATTERN.test(value)) return false;
	const date = new Date(`${value}T00:00:00Z`);
	return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function validateTaskForm(values: TaskFormValues): TaskFormErrors {
	const errors: TaskFormErrors = {};

	if (!values.title.trim()) {
		errors.title = 'Informe um título para a tarefa.';
	} else if (values.title.trim().length > MAX_TASK_TITLE) {
		errors.title = 'O título pode ter no máximo 255 caracteres.';
	}

	if (values.description.length > MAX_TASK_DESCRIPTION) {
		errors.description = 'A descrição pode ter no máximo 20.000 caracteres.';
	}

	if (values.due_date && !isValidDateInput(values.due_date)) {
		errors.due_date = 'Informe um prazo válido.';
	}

	if (!values.column_id) {
		errors.column_id = 'Selecione uma coluna para a tarefa.';
	}

	if (values.technology_ids.length > MAX_TASK_TECHNOLOGIES) {
		errors.technology_ids = TASK_TECHNOLOGIES_LIMIT_MESSAGE;
	}

	return errors;
}

/** Resolve os ids selecionados do formulário pelos nomes conhecidos do catálogo. */
export function selectedTaskTechnologies(
	technologyIds: readonly string[],
	known: readonly TaskTechnology[]
): TaskTechnology[] {
	const names = new Map(known.map((technology) => [technology.id, technology.name]));
	return [...new Set(technologyIds)].map((id) => ({ id, name: names.get(id) ?? id }));
}

/** Monta o corpo do PATCH com os campos que o drawer edita. */
export function taskPatchFromForm(values: TaskFormValues): TaskPatch {
	const description = values.description.trim();

	return {
		title: values.title.trim(),
		description: description || null,
		assignee_id: values.assignee_id || null,
		priority: values.priority,
		due_date: values.due_date ? `${values.due_date}T12:00:00.000Z` : null,
		column_id: values.column_id,
		area_id: values.area_id || null,
		technology_ids: [...new Set(values.technology_ids)]
	};
}

/**
 * Reflete a tarefa salva no quadro local: atualiza os campos e a move de
 * coluna quando o destino existe, sem depender de recarregar a página.
 */
export function applyTaskChange(columns: HomeColumn[], change: TaskMutation): HomeColumn[] {
	if (!columns.some((column) => column.id === change.column_id)) return columns;

	const updated = {
		id: change.id,
		column_id: change.column_id,
		title: change.title,
		description: change.description,
		assignee_id: change.assignee_id,
		priority: change.priority,
		due_date: change.due_date,
		position: change.position,
		moved_at: change.moved_at,
		area: change.area,
		technologies: change.technologies
	};

	return columns.map((column) => {
		const remaining = column.tasks.filter((task) => task.id !== change.id);
		const tasks =
			column.id === change.column_id
				? [...remaining, updated].sort((left, right) => left.position - right.position)
				: remaining;
		return { ...column, tasks };
	});
}
