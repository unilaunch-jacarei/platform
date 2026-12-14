import { describe, expect, test } from 'bun:test';
import { appendTaskActivity, parseTaskActivityPage } from './task-activity.ts';

const change = {
	id: 'audit-1',
	kind: 'change',
	action: 'UPDATED',
	description: "Alterado prioridade de 'Média' para 'Alta'",
	actor: { id: 'user-1', nome: 'Ana', email: 'ana@example.com' },
	created_at: '2026-12-13T10:00:00'
};

const comment = {
	id: 'comment-1',
	kind: 'comment',
	action: null,
	description: 'Combinado: entrego a revisão na sexta.',
	actor: { id: 'user-2', nome: 'Bruno', email: 'bruno@example.com' },
	created_at: '2026-12-13T09:00:00'
};

describe('parseTaskActivityPage', () => {
	test('lê a imagem de perfil do ator e descarta payload malformado', () => {
		const comImagem = parseTaskActivityPage({
			items: [{ ...change, actor: { ...change.actor, imagem: { versao: 'v1' } } }]
		});
		const semImagem = parseTaskActivityPage({
			items: [{ ...change, actor: { ...change.actor, imagem: 'foto.png' } }]
		});
		const semAtor = parseTaskActivityPage({ items: [{ ...change, actor: null }] });

		expect(comImagem.items[0].actor?.imagem).toEqual({ versao: 'v1' });
		expect(semImagem.items[0].actor?.imagem).toBeNull();
		expect(semAtor.items[0].actor).toBeNull();
	});

	test('lê itens com ator, descrição e instante', () => {
		const page = parseTaskActivityPage({
			items: [change, comment],
			next_cursor: 'cursor-1',
			has_more: true
		});

		expect(page.items.map((item) => item.id)).toEqual(['audit-1', 'comment-1']);
		expect(page.items[0].kind).toBe('change');
		expect(page.items[0].action).toBe('UPDATED');
		expect(page.items[0].description).toBe("Alterado prioridade de 'Média' para 'Alta'");
		expect(page.items[0].actor?.nome).toBe('Ana');
		expect(page.items[1].kind).toBe('comment');
		expect(page.items[1].action).toBeNull();
		expect(page.next_cursor).toBe('cursor-1');
		expect(page.has_more).toBe(true);
	});

	test('descarta item sem instante, sem descrição ou com origem desconhecida', () => {
		const page = parseTaskActivityPage({
			items: [
				{ ...change, id: 'sem-instante', created_at: 'ontem' },
				{ ...change, id: 'sem-descricao', description: '   ' },
				{ ...change, id: 'origem-estranha', kind: 'notification' },
				comment
			]
		});

		expect(page.items.map((item) => item.id)).toEqual(['comment-1']);
	});

	test('aceita item sem ator e normaliza campos ausentes', () => {
		const page = parseTaskActivityPage({
			items: [{ id: 'audit-2', kind: 'change', description: 'Tarefa criada', created_at: '2026-12-13' }],
			next_cursor: 42,
			has_more: 'sim'
		});

		expect(page.items[0].actor).toBeNull();
		expect(page.items[0].action).toBeNull();
		expect(page.next_cursor).toBeNull();
		expect(page.has_more).toBe(false);
	});

	test('página inválida vira página vazia', () => {
		expect(parseTaskActivityPage(null)).toEqual({ items: [], next_cursor: null, has_more: false });
		expect(parseTaskActivityPage({ items: 'nada' })).toEqual({
			items: [],
			next_cursor: null,
			has_more: false
		});
	});

	test('não anuncia mais páginas quando o cursor não veio', () => {
		const page = parseTaskActivityPage({ items: [change], has_more: true });

		expect(page.next_cursor).toBeNull();
		expect(page.has_more).toBe(false);
	});
});

describe('appendTaskActivity', () => {
	test('acrescenta a página seguinte sem duplicar itens já exibidos', () => {
		const first = parseTaskActivityPage({ items: [change, comment], has_more: true }).items;
		const second = parseTaskActivityPage({
			items: [{ ...comment, description: 'Repetido' }, { ...change, id: 'audit-2' }]
		}).items;

		const merged = appendTaskActivity(first, second);

		expect(merged.map((item) => item.id)).toEqual(['audit-1', 'comment-1', 'audit-2']);
		expect(merged[1].description).toBe('Combinado: entrego a revisão na sexta.');
	});

	test('devolve a mesma lista quando a página seguinte está vazia', () => {
		const current = parseTaskActivityPage({ items: [change] }).items;

		expect(appendTaskActivity(current, [])).toBe(current);
	});
});
