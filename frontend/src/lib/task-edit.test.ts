import { describe, expect, test } from 'bun:test';
import type { HomeColumn } from './boards.ts';
import type { TaskDetail, TaskMutation } from './task-detail.ts';
import {
	applyTaskChange,
	selectedTaskTechnologies,
	taskFormFromDetail,
	taskPatchFromForm,
	validateTaskForm
} from './task-edit.ts';

const detail: TaskDetail = {
	id: 'task-1',
	title: 'Entregar o detalhe',
	description: 'Abrir o cartão e ler.',
	description_html: '<p>Abrir o cartão e ler.</p>',
	column: { id: 'column-backlog', name: 'A Fazer', status: 'todo' },
	assignee: { id: 'user-1', nome: 'Ana', email: 'ana@example.com', imagem: null },
	area: { id: 'area-backend', name: 'Backend' },
	technologies: [{ id: 'tech-python', name: 'Python' }],
	priority: 'high',
	due_date: '2026-12-20T12:00:00',
	position: 1,
	moved_at: '2026-12-01T09:00:00',
	created_at: '2026-12-01T09:00:00',
	updated_at: '2026-12-01T09:00:00',
	completed_at: null
};

function columnsFixture(): HomeColumn[] {
	return [
		{
			id: 'column-backlog',
			name: 'A Fazer',
			status: 'todo',
			position: 0,
			tasks: [
				{
					id: 'task-1',
					column_id: 'column-backlog',
					title: 'Entregar o detalhe',
					description: 'Abrir o cartão e ler.',
					assignee_id: 'user-1',
					priority: 'high',
					due_date: '2026-12-20T12:00:00',
					position: 1,
					moved_at: '2026-12-01T09:00:00',
					area: { id: 'area-backend', name: 'Backend' },
					technologies: [{ id: 'tech-python', name: 'Python' }]
				},
				{
					id: 'task-2',
					column_id: 'column-backlog',
					title: 'Outra tarefa',
					description: null,
					assignee_id: null,
					priority: 'low',
					due_date: null,
					position: 0,
					moved_at: null,
					area: null,
					technologies: []
				}
			]
		},
		{
			id: 'column-done',
			name: 'Concluído',
			status: 'done',
			position: 1,
			tasks: []
		}
	];
}

function mutation(overrides: Partial<TaskMutation> = {}): TaskMutation {
	return {
		id: 'task-1',
		column_id: 'column-done',
		title: 'Entregar o detalhe revisado',
		description: null,
		assignee_id: null,
		priority: 'urgent',
		due_date: null,
		position: 1,
		moved_at: '2026-12-13T10:00:00',
		created_at: '2026-12-01T09:00:00',
		updated_at: '2026-12-13T10:00:00',
		completed_at: '2026-12-13T10:00:00',
		area: { id: 'area-frontend', name: 'Frontend' },
		technologies: [
			{ id: 'tech-svelte', name: 'Svelte' },
			{ id: 'tech-ts', name: 'TypeScript' }
		],
		...overrides
	};
}

describe('taskFormFromDetail', () => {
	test('leva o detalhe para o formulário com prazo no formato do campo de data', () => {
		expect(taskFormFromDetail(detail)).toEqual({
			title: 'Entregar o detalhe',
			description: 'Abrir o cartão e ler.',
			assignee_id: 'user-1',
			priority: 'high',
			due_date: '2026-12-20',
			column_id: 'column-backlog',
			area_id: 'area-backend',
			technology_ids: ['tech-python']
		});
	});

	test('normaliza campos opcionais ausentes', () => {
		const form = taskFormFromDetail({
			...detail,
			description: null,
			assignee: null,
			due_date: null,
			area: null,
			technologies: []
		});

		expect(form.description).toBe('');
		expect(form.assignee_id).toBe('');
		expect(form.due_date).toBe('');
		expect(form.area_id).toBe('');
		expect(form.technology_ids).toEqual([]);
	});
});

describe('validateTaskForm', () => {
	const valid = {
		title: 'Plano revisado',
		description: 'Texto novo',
		assignee_id: '',
		priority: 'medium' as const,
		due_date: '2026-12-20',
		column_id: 'column-backlog',
		area_id: '',
		technology_ids: []
	};

	test('aceita um formulário completo', () => {
		expect(validateTaskForm(valid)).toEqual({});
	});

	test('exige título e coluna', () => {
		const errors = validateTaskForm({ ...valid, title: '   ', column_id: '' });

		expect(errors.title).toBe('Informe um título para a tarefa.');
		expect(errors.column_id).toBe('Selecione uma coluna para a tarefa.');
	});

	test('limita o tamanho do título e da descrição', () => {
		const errors = validateTaskForm({
			...valid,
			title: 'a'.repeat(256),
			description: 'b'.repeat(20001)
		});

		expect(errors.title).toBe('O título pode ter no máximo 255 caracteres.');
		expect(errors.description).toBe('A descrição pode ter no máximo 20.000 caracteres.');
	});

	test('recusa prazo fora do calendário', () => {
		expect(validateTaskForm({ ...valid, due_date: '2026-13-40' }).due_date).toBe(
			'Informe um prazo válido.'
		);
		expect(validateTaskForm({ ...valid, due_date: '' }).due_date).toBeUndefined();
	});

	test('limita a seleção a dez tecnologias', () => {
		const errors = validateTaskForm({
			...valid,
			technology_ids: Array.from({ length: 11 }, (_, index) => `tech-${index}`)
		});

		expect(errors.technology_ids).toBe('Selecione no máximo 10 tecnologias.');
	});
});

describe('taskPatchFromForm', () => {
	test('apara texto e transforma campo vazio em nulo', () => {
		expect(
			taskPatchFromForm({
				title: '  Plano revisado  ',
				description: '   ',
				assignee_id: '',
				priority: 'urgent',
				due_date: '',
				column_id: 'column-done',
				area_id: '',
				technology_ids: []
			})
		).toEqual({
			title: 'Plano revisado',
			description: null,
			assignee_id: null,
			priority: 'urgent',
			due_date: null,
			column_id: 'column-done',
			area_id: null,
			technology_ids: []
		});
	});

	test('envia o prazo como instante do dia escolhido', () => {
		expect(
			taskPatchFromForm({
				title: 'Plano',
				description: 'Texto',
				assignee_id: 'user-1',
				priority: 'medium',
				due_date: '2026-12-20',
				column_id: 'column-done',
				area_id: 'area-backend',
				technology_ids: ['tech-python', 'tech-python', 'tech-spring']
			})
		).toMatchObject({
			due_date: '2026-12-20T12:00:00.000Z',
			area_id: 'area-backend',
			technology_ids: ['tech-python', 'tech-spring']
		});
	});
});

describe('applyTaskChange', () => {
	test('move a tarefa para a coluna de destino e aplica os campos', () => {
		const columns = applyTaskChange(columnsFixture(), mutation());

		const backlog = columns.find((column) => column.id === 'column-backlog');
		const done = columns.find((column) => column.id === 'column-done');

		expect(backlog?.tasks.map((task) => task.id)).toEqual(['task-2']);
		expect(done?.tasks.map((task) => task.id)).toEqual(['task-1']);
		expect(done?.tasks[0]).toMatchObject({
			title: 'Entregar o detalhe revisado',
			description: null,
			assignee_id: null,
			priority: 'urgent',
			due_date: null,
			column_id: 'column-done',
			moved_at: '2026-12-13T10:00:00',
			area: { id: 'area-frontend', name: 'Frontend' },
			technologies: [
				{ id: 'tech-svelte', name: 'Svelte' },
				{ id: 'tech-ts', name: 'TypeScript' }
			]
		});
	});

	test('atualiza os campos mantendo a tarefa na mesma coluna', () => {
		const columns = applyTaskChange(columnsFixture(), mutation({ column_id: 'column-backlog' }));

		expect(columns[0].tasks.map((task) => task.id)).toEqual(['task-2', 'task-1']);
		expect(columns[0].tasks[1].title).toBe('Entregar o detalhe revisado');
	});

	test('ignora uma coluna de destino desconhecida', () => {
		const original = columnsFixture();

		expect(applyTaskChange(original, mutation({ column_id: 'coluna-fantasma' }))).toEqual(
			original
		);
	});
});

describe('selectedTaskTechnologies', () => {
	test('resolve os ids do formulário pelos nomes conhecidos sem duplicar', () => {
		expect(
			selectedTaskTechnologies(
				['tech-spring', 'tech-python', 'tech-spring', 'tech-nova'],
				[
					{ id: 'tech-python', name: 'Python' },
					{ id: 'tech-spring', name: 'Spring' }
				]
			)
		).toEqual([
			{ id: 'tech-spring', name: 'Spring' },
			{ id: 'tech-python', name: 'Python' },
			{ id: 'tech-nova', name: 'tech-nova' }
		]);
	});
});
