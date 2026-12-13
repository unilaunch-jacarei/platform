import { describe, expect, test } from 'bun:test';
import {
	MAX_TASK_COMMENT,
	parseTaskComment,
	parseTaskCommentList,
	removeTaskComment,
	replaceTaskComment,
	taskCommentError,
	type TaskComment
} from './task-comments';

const payload = {
	id: 'comment-1',
	task_id: 'task-1',
	parent_id: null,
	content: 'Primeira linha\nsegunda linha',
	content_html: '<p>Primeira linha<br>segunda linha</p>',
	author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
	is_own: true,
	is_edited: false,
	edited_at: null,
	created_at: '2026-12-13T10:00:00',
	updated_at: '2026-12-13T10:00:00'
};

function comment(overrides: Partial<TaskComment> = {}): TaskComment {
	return { ...(parseTaskComment(payload) as TaskComment), ...overrides };
}

describe('parseTaskComment', () => {
	test('lê o comentário com autor, markdown renderizado e estado de edição', () => {
		const parsed = parseTaskComment(payload);

		expect(parsed?.content).toBe('Primeira linha\nsegunda linha');
		expect(parsed?.content_html).toBe('<p>Primeira linha<br>segunda linha</p>');
		expect(parsed?.author.nome).toBe('Ana');
		expect(parsed?.is_own).toBe(true);
		expect(parsed?.is_edited).toBe(false);
		expect(parsed?.parent_id).toBeNull();
	});

	test('marca o comentário editado pelo edited_at', () => {
		const parsed = parseTaskComment({
			...payload,
			edited_at: '2026-12-13T11:00:00',
			is_edited: true
		});

		expect(parsed?.is_edited).toBe(true);
		expect(parsed?.edited_at).toBe('2026-12-13T11:00:00');
	});

	test('devolve null quando falta conteúdo, data ou autor', () => {
		expect(parseTaskComment({ ...payload, id: undefined })).toBeNull();
		expect(parseTaskComment({ ...payload, content: undefined })).toBeNull();
		expect(parseTaskComment({ ...payload, created_at: undefined })).toBeNull();
		expect(parseTaskComment({ ...payload, author: undefined })).toBeNull();
		expect(parseTaskComment(null)).toBeNull();
	});

	test('normaliza campos opcionais ausentes sem quebrar a lista', () => {
		const parsed = parseTaskComment({
			...payload,
			parent_id: undefined,
			content_html: undefined,
			is_own: 'sim'
		});

		expect(parsed?.parent_id).toBeNull();
		expect(parsed?.content_html).toBeNull();
		expect(parsed?.is_own).toBe(false);
	});

	test('lista descarta itens inválidos e mantém a ordem', () => {
		const parsed = parseTaskCommentList([payload, { id: 'quebrado' }, { ...payload, id: 'c-2' }]);

		expect(parsed.map((item) => item.id)).toEqual(['comment-1', 'c-2']);
		expect(parseTaskCommentList({ items: [] })).toEqual([]);
	});

	test('lê a versão da imagem do autor, com presença, ausência e payload malformado', () => {
		const comImagem = parseTaskComment({
			...payload,
			author: {
				id: 'user-1',
				nome: 'Ana',
				email: 'ana@example.com',
				imagem: { versao: '6f2a8c1e-0000-4000-8000-000000000003' }
			}
		});
		const semImagem = parseTaskComment(payload);
		const malformada = parseTaskComment({
			...payload,
			author: { id: 'user-1', nome: 'Ana', email: 'ana@example.com', imagem: 'foto.png' }
		});

		expect(comImagem?.author.imagem).toEqual({
			versao: '6f2a8c1e-0000-4000-8000-000000000003'
		});
		expect(semImagem?.author.imagem).toBeNull();
		expect(malformada?.author.imagem).toBeNull();
	});
});

describe('taskCommentError', () => {
	test('recusa comentário vazio', () => {
		expect(taskCommentError('')).toBe('Escreva um comentário.');
		expect(taskCommentError('   \n  ')).toBe('Escreva um comentário.');
	});

	test('aceita markdown com quebras de linha e o limite exato', () => {
		expect(taskCommentError('**oi**\n\n- um\n- dois')).toBeNull();
		expect(taskCommentError('a'.repeat(MAX_TASK_COMMENT))).toBeNull();
	});

	test('recusa acima de 5.000 caracteres', () => {
		expect(taskCommentError('a'.repeat(MAX_TASK_COMMENT + 1))).toBe(
			'O comentário pode ter no máximo 5.000 caracteres.'
		);
	});
});

describe('replaceTaskComment e removeTaskComment', () => {
	test('troca o comentário editado sem mudar a posição', () => {
		const list = [comment({ id: 'a' }), comment({ id: 'b' }), comment({ id: 'c' })];

		const updated = replaceTaskComment(
			list,
			comment({ id: 'b', content: 'Editado', is_edited: true })
		);

		expect(updated.map((item) => item.id)).toEqual(['a', 'b', 'c']);
		expect(updated[1].content).toBe('Editado');
		expect(updated[1].is_edited).toBe(true);
	});

	test('ignora a edição de um comentário que não está na lista', () => {
		const list = [comment({ id: 'a' })];

		expect(replaceTaskComment(list, comment({ id: 'z' }))).toEqual(list);
	});

	test('remove o comentário apagado', () => {
		const list = [comment({ id: 'a' }), comment({ id: 'b' })];

		expect(removeTaskComment(list, 'a').map((item) => item.id)).toEqual(['b']);
	});

	test('remove as respostas do comentário apagado', () => {
		const list = [
			comment({ id: 'a' }),
			comment({ id: 'b', parent_id: 'a' }),
			comment({ id: 'c' })
		];

		expect(removeTaskComment(list, 'a').map((item) => item.id)).toEqual(['c']);
	});
});
