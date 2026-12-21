import { expect, test } from 'bun:test';
import {
	formatCicloJornada,
	parseProjetoResumo,
	parseProjetosResumo,
	projectMemberLabel,
	projectMemberRoleLabel,
	roleForProjeto
} from './projeto';

test('interpreta o resumo do Projeto com membros e progresso', () => {
	const projeto = parseProjetoResumo({
		id: 'p1',
		title: 'Projeto Alfa',
		description: 'Site da ONG',
		owner_id: 'u1',
		columns: [
			{
				id: 'c1',
				name: 'A Fazer',
				status: 'backlog',
				tasks: [
					{ id: 't1', column_id: 'c1', title: 'Tarefa 1' },
					{ id: 't2', column_id: 'c1', title: 'Tarefa 2' }
				]
			},
			{
				id: 'c2',
				name: 'Concluído',
				status: 'done',
				tasks: [{ id: 't3', column_id: 'c2', title: 'Tarefa 3' }]
			}
		],
		members: [
			{
				id: 'm1',
				user_id: 'u1',
				role: 'owner',
				user: { id: 'u1', nome: 'Lia', email: 'lia@example.com' }
			},
			{
				id: 'm2',
				user_id: 'u2',
				role: 'viewer',
				user: { id: 'u2', nome: '', email: 'cliente@example.com' }
			}
		]
	});

	expect(projeto).not.toBeNull();
	expect(projeto!.id).toBe('p1');
	expect(projeto!.progress).toBe(33);
	expect(projeto!.taskCount).toBe(3);
	expect(projeto!.doneCount).toBe(1);
	expect(projeto!.members.length).toBe(2);
	expect(projeto!.members[0].label).toBe('Lia');
	expect(projeto!.members[1].label).toBe('cliente@example.com');
	expect(roleForProjeto(projeto!, 'u1')).toBe('owner');
	expect(roleForProjeto(projeto!, 'u2')).toBe('viewer');
	expect(roleForProjeto(projeto!, 'u3')).toBeNull();
});

test('descarta payloads inválidos e lista vazia', () => {
	expect(parseProjetoResumo(null)).toBeNull();
	expect(parseProjetoResumo({ id: 'p1' })).toBeNull();
	expect(parseProjetosResumo(null)).toEqual([]);
	expect(parseProjetosResumo('nada')).toEqual([]);
	const lista = parseProjetosResumo([
		{ id: 'p1', title: 'Ok' },
		{ id: 'sem-titulo' },
		{ title: 'Sem id' }
	]);
	expect(lista.map((projeto) => projeto.id)).toEqual(['p1']);
	expect(lista[0].title).toBe('Ok');
});

test('rotula os papéis por Projeto em PT-BR canônico', () => {
	expect(projectMemberRoleLabel('owner')).toBe('Gerente');
	expect(projectMemberRoleLabel('admin')).toBe('Gerente');
	expect(projectMemberRoleLabel('member')).toBe('Desenvolvedor');
	expect(projectMemberRoleLabel('viewer')).toBe('Cliente');
	expect(projectMemberLabel('Lia', 'lia@example.com', null)).toBe('Lia');
	expect(projectMemberLabel('', 'lia@example.com', null)).toBe('lia@example.com');
	expect(projectMemberLabel('', '', null)).toBe('Membro do Projeto');
});

test('formata o ciclo de vida do Projeto', () => {
	expect(formatCicloJornada('contratando')).toEqual({ label: 'Contratando', tone: 'warning' });
	expect(formatCicloJornada(undefined)).toEqual({ label: 'Em andamento', tone: 'brand' });
});

test('o resumo do Projeto é serializável nos dados de load (sem funções)', () => {
	// O SvelteKit serializa os dados de `load` com devalue: um método no objeto
	// (ex.: `roleFor`) derruba a renderização com `load_not_serializable`.
	const projeto = parseProjetoResumo({
		id: 'p1',
		title: 'Projeto Alfa',
		owner_id: 'u1',
		columns: [],
		members: []
	})!;
	for (const value of Object.values(projeto)) {
		expect(typeof value).not.toBe('function');
	}
	expect(Object.getPrototypeOf(projeto)).toBe(Object.prototype);
	expect(() => JSON.stringify(projeto)).not.toThrow();
});
