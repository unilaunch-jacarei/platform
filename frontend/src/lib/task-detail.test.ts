import { describe, expect, test } from 'bun:test';
import {
	formatTaskDate,
	formatTaskDateTime,
	formatTaskShortDate,
	parseTaskDetail,
	parseTaskMutation
} from './task-detail';

const payload = {
	id: 'task-1',
	column_id: 'column-done',
	title: 'Entregar o detalhe',
	description: 'Abrir o cartão e ler.',
	assignee_id: 'user-1',
	priority: 'urgent',
	due_date: '2026-12-20T12:00:00',
	position: 2,
	completed_at: '2026-12-13T15:40:00',
	moved_at: '2026-12-13T15:40:00',
	created_at: '2026-12-01T09:00:00',
	updated_at: '2026-12-13T15:40:00',
	column: { id: 'column-done', name: 'Concluído', status: 'done' },
	assignee: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
	area: { id: 'area-backend', name: 'Backend' },
	technologies: [
		{ id: 'tech-python', name: 'Python' },
		{ id: 'tech-spring', name: 'Spring' }
	],
	description_html: '<p>Abrir o cartão e ler.</p>'
};

describe('parseTaskDetail', () => {
	test('lê coluna, responsável e datas do detalhe', () => {
		const detail = parseTaskDetail(payload);

		expect(detail).not.toBeNull();
		expect(detail?.title).toBe('Entregar o detalhe');
		expect(detail?.description).toBe('Abrir o cartão e ler.');
		expect(detail?.description_html).toBe('<p>Abrir o cartão e ler.</p>');
		expect(detail?.column).toEqual({ id: 'column-done', name: 'Concluído', status: 'done' });
		expect(detail?.assignee).toEqual({
			id: 'user-1',
			nome: 'Ana',
			email: 'ana@example.com',
			imagem: null
		});
		expect(detail?.priority).toBe('urgent');
		expect(detail?.position).toBe(2);
		expect(detail?.completed_at).toBe('2026-12-13T15:40:00');
		expect(detail?.moved_at).toBe('2026-12-13T15:40:00');
		expect(detail?.created_at).toBe('2026-12-01T09:00:00');
		expect(detail?.area).toEqual({ id: 'area-backend', name: 'Backend' });
		expect(detail?.technologies).toEqual([
			{ id: 'tech-python', name: 'Python' },
			{ id: 'tech-spring', name: 'Spring' }
		]);
	});

	test('normaliza área e tecnologias ausentes ou malformadas', () => {
		const absence = parseTaskDetail({
			...payload,
			area: undefined,
			technologies: undefined
		});
		expect(absence?.area).toBeNull();
		expect(absence?.technologies).toEqual([]);

		const malformed = parseTaskDetail({
			...payload,
			area: { id: 'area-sem-nome' },
			technologies: [
				{ id: 'tech-python', name: 'Python' },
				{ id: 'sem-nome' },
				{ name: 'Sem id' },
				'Python'
			]
		});
		expect(malformed?.area).toBeNull();
		expect(malformed?.technologies).toEqual([{ id: 'tech-python', name: 'Python' }]);

		expect(parseTaskDetail({ ...payload, area: 'Backend', technologies: {} })?.area).toBeNull();
		expect(
			parseTaskDetail({ ...payload, area: 'Backend', technologies: {} })?.technologies
		).toEqual([]);
	});

	test('descarta payload sem identificador, título ou coluna', () => {
		expect(parseTaskDetail(null)).toBeNull();
		expect(parseTaskDetail({ ...payload, id: undefined })).toBeNull();
		expect(parseTaskDetail({ ...payload, title: 42 })).toBeNull();
		expect(parseTaskDetail({ ...payload, column: null })).toBeNull();
		expect(parseTaskDetail({ ...payload, column: { id: 'column-done' } })).toBeNull();
	});

	test('normaliza tarefa sem responsável, prazo e conclusão', () => {
		const detail = parseTaskDetail({
			...payload,
			assignee_id: null,
			assignee: null,
			due_date: null,
			completed_at: null,
			moved_at: null,
			description: null
		});

		expect(detail?.assignee).toBeNull();
		expect(detail?.due_date).toBeNull();
		expect(detail?.completed_at).toBeNull();
		expect(detail?.moved_at).toBeNull();
		expect(detail?.description).toBeNull();
	});

	test('ignora prévia de markdown ausente ou inválida', () => {
		expect(parseTaskDetail({ ...payload, description_html: undefined })?.description_html).toBeNull();
		expect(parseTaskDetail({ ...payload, description_html: 42 })?.description_html).toBeNull();
		expect(parseTaskDetail({ ...payload, description_html: '' })?.description_html).toBeNull();
	});

	test('descarta datas e prioridade inválidas sem perder o detalhe', () => {
		const detail = parseTaskDetail({
			...payload,
			priority: 'super_urgente',
			due_date: 'ontem',
			completed_at: '',
			moved_at: 'ontem',
			created_at: 123
		});

		expect(detail?.priority).toBe('medium');
		expect(detail?.due_date).toBeNull();
		expect(detail?.completed_at).toBeNull();
		expect(detail?.moved_at).toBeNull();
		expect(detail?.created_at).toBeNull();
	});

	test('herda o status da coluna pelo nome quando o payload não traz status', () => {
		const detail = parseTaskDetail({
			...payload,
			column: { id: 'column-done', name: 'Finalizadas' }
		});

		expect(detail?.column.status).toBe('done');
	});

	test('lê a versão da imagem do responsável, aceitando ausência e payload malformado', () => {
		const comImagem = parseTaskDetail({
			...payload,
			assignee: {
				id: 'user-1',
				nome: 'Ana',
				email: 'ana@example.com',
				imagem: { versao: '6f2a8c1e-0000-4000-8000-000000000002' }
			}
		});
		const semImagem = parseTaskDetail({
			...payload,
			assignee: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' }
		});
		const malformada = parseTaskDetail({
			...payload,
			assignee: {
				id: 'user-1',
				nome: 'Ana',
				email: 'ana@example.com',
				imagem: { versao: '' }
			}
		});

		expect(comImagem?.assignee?.imagem).toEqual({
			versao: '6f2a8c1e-0000-4000-8000-000000000002'
		});
		expect(semImagem?.assignee?.imagem).toBeNull();
		expect(malformada?.assignee?.imagem).toBeNull();
	});
});

describe('parseTaskMutation', () => {
	test('lê a tarefa devolvida pelo PATCH', () => {
		const task = parseTaskMutation({
			...payload,
			column_id: 'column-backlog',
			assignee_id: null,
			assignee: undefined
		});

		expect(task?.id).toBe('task-1');
		expect(task?.column_id).toBe('column-backlog');
		expect(task?.title).toBe('Entregar o detalhe');
		expect(task?.priority).toBe('urgent');
		expect(task?.assignee_id).toBeNull();
		expect(task?.position).toBe(2);
		expect(task?.completed_at).toBe('2026-12-13T15:40:00');
		expect(task?.moved_at).toBe('2026-12-13T15:40:00');
		expect(task?.area).toEqual({ id: 'area-backend', name: 'Backend' });
		expect(task?.technologies).toEqual([
			{ id: 'tech-python', name: 'Python' },
			{ id: 'tech-spring', name: 'Spring' }
		]);
	});

	test('normaliza área e tecnologias ausentes ou inválidas no PATCH', () => {
		const task = parseTaskMutation({
			...payload,
			column_id: 'column-backlog',
			area: { name: 'Backend' },
			technologies: [{ id: 'tech-python' }, { id: 'tech-spring', name: 'Spring' }]
		});

		expect(task?.area).toBeNull();
		expect(task?.technologies).toEqual([{ id: 'tech-spring', name: 'Spring' }]);
	});

	test('descarta resposta sem identificador, coluna ou título', () => {
		expect(parseTaskMutation(null)).toBeNull();
		expect(parseTaskMutation({ ...payload, id: undefined })).toBeNull();
		expect(parseTaskMutation({ ...payload, column_id: undefined })).toBeNull();
		expect(parseTaskMutation({ ...payload, title: 42 })).toBeNull();
	});

	test('normaliza prioridade e datas inválidas', () => {
		const task = parseTaskMutation({
			...payload,
			priority: 'super_urgente',
			due_date: 'ontem',
			moved_at: 12,
			updated_at: 12
		});

		expect(task?.priority).toBe('medium');
		expect(task?.due_date).toBeNull();
		expect(task?.moved_at).toBeNull();
		expect(task?.updated_at).toBeNull();
	});
});

describe('datas do detalhe', () => {
	test('formata o dia com ano para prazo e conclusão', () => {
		expect(formatTaskDate('2026-12-20T12:00:00')).toBe('20/12/2026');
		expect(formatTaskDate('2026-01-05T23:30:00')).toBe('05/01/2026');
	});

	test('formata a conclusão com o horário', () => {
		expect(formatTaskDateTime('2026-12-13T15:40:00')).toBe('13/12/2026 às 15:40');
	});

	test('formata a data curta do cartão em dia e mês', () => {
		expect(formatTaskShortDate('2026-12-13T15:40:00')).toBe('13/12');
		expect(formatTaskShortDate('2026-01-05T23:30:00')).toBe('05/01');
	});

	test('devolve null para data ausente ou inválida', () => {
		expect(formatTaskDate(null)).toBeNull();
		expect(formatTaskDate('ontem')).toBeNull();
		expect(formatTaskShortDate(null)).toBeNull();
		expect(formatTaskShortDate('ontem')).toBeNull();
		expect(formatTaskDateTime(null)).toBeNull();
		expect(formatTaskDateTime('')).toBeNull();
	});
});
