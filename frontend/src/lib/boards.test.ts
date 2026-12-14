import { expect, test } from 'bun:test';
import {
	boardProgress,
	canPublishInProject,
	parseBoard,
	parseColumnStatus,
	PRIORITY_LABELS,
	PRIORITY_OPTIONS,
	resolveDeepLinkTask,
	taskChip,
	type HomeBoard,
	type HomeColumnStatus
} from './boards';

test('expõe os rótulos de prioridade num único lugar', () => {
	expect(PRIORITY_LABELS).toEqual({
		low: 'Baixa',
		medium: 'Média',
		high: 'Alta',
		urgent: 'Urgente'
	});
	expect(PRIORITY_OPTIONS).toEqual([
		{ value: 'low', label: 'Baixa' },
		{ value: 'medium', label: 'Média' },
		{ value: 'high', label: 'Alta' },
		{ value: 'urgent', label: 'Urgente' }
	]);
});

test('calcula o progresso pelo status de todas as colunas', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		columns: [
			{
				id: 'testing',
				name: 'Em teste',
				status: 'testing',
				tasks: [{ id: 'task-1', column_id: 'testing', title: 'Testar' }]
			},
			{
				id: 'delivered',
				name: 'Entregue',
				status: 'done',
				tasks: [{ id: 'task-2', column_id: 'delivered', title: 'Entregar' }]
			},
			{
				id: 'published',
				name: 'Publicado',
				status: 'done',
				tasks: [{ id: 'task-3', column_id: 'published', title: 'Publicar' }]
			}
		]
	});

	expect(board && boardProgress(board.columns)).toBe(67);
});

test('lê a última movimentação da tarefa, aceitando ausência e data malformada', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		columns: [
			{
				id: 'todo',
				name: 'A Fazer',
				status: 'backlog',
				tasks: [
					{
						id: 't1',
						column_id: 'todo',
						title: 'Com data',
						moved_at: '2026-12-13T15:40:00Z'
					},
					{ id: 't2', column_id: 'todo', title: 'Sem data' },
					{ id: 't3', column_id: 'todo', title: 'Data inválida', moved_at: 'ontem' }
				]
			}
		]
	});

	expect(board?.columns[0].tasks.map((task) => task.moved_at)).toEqual([
		'2026-12-13T15:40:00Z',
		null,
		null
	]);
});

test('descarta payloads inválidos', () => {
	expect(parseBoard(null)).toBeNull();
	expect(parseBoard({ id: 'sem-titulo' })).toBeNull();
});

test('ordena colunas e tarefas e mapeia membros', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		owner_id: 'owner',
		columns: [
			{
				id: 'done',
				name: 'Feito',
				status: 'done',
				position: 2,
				tasks: [
					{ id: 't2', column_id: 'done', title: 'Segunda', position: 2 },
					{ id: 't1', column_id: 'done', title: 'Primeira', position: 1 }
				]
			},
			{ id: 'todo', name: 'A fazer', status: 'todo', position: 1, tasks: [] }
		],
		members: [
			{
				id: 'm1',
				user_id: 'u1',
				role: 'admin',
				user: { email: 'ana@example.com', nome: 'Ana' }
			}
		]
	});

	expect(board?.columns.map((column) => column.id)).toEqual(['todo', 'done']);
	expect(board?.columns[1].tasks.map((task) => task.title)).toEqual(['Primeira', 'Segunda']);
	expect(board?.members[0]).toMatchObject({ email: 'ana@example.com', role: 'admin' });
});

test('reconhece os sete status do fluxo no parse', () => {
	const statuses: HomeColumnStatus[] = [
		'backlog',
		'refinement',
		'todo',
		'in_progress',
		'ready_for_testing',
		'testing',
		'done'
	];
	for (const status of statuses) {
		expect(parseColumnStatus(status)).toBe(status);
	}
	expect(parseColumnStatus('review', 'Em review')).toBe('ready_for_testing');
	expect(parseColumnStatus('review')).toBe('todo');
});

test('infere o status pelo nome quando o backend não envia status', () => {
	const porNome: [string, HomeColumnStatus][] = [
		['Backlog', 'backlog'],
		['Em refinamento', 'refinement'],
		['A Fazer', 'todo'],
		['Em andamento', 'in_progress'],
		['Pronto pra testes', 'ready_for_testing'],
		['Em teste', 'testing'],
		['Concluído', 'done']
	];
	for (const [nome, status] of porNome) {
		expect(parseColumnStatus(undefined, nome)).toBe(status);
	}

	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		columns: [{ id: 'done', name: 'Concluído', tasks: [] }]
	});

	expect(board?.columns[0].status).toBe('done');
});

test('progresso é 0 quando não há tarefas', () => {
	expect(boardProgress([])).toBe(0);
});

test('mensagem da rota do BFF não quebra o quadro', () => {
	expect(parseBoard({ id: 'board', title: 'Projeto', members: 'x' })).toMatchObject({
		members: []
	});
});

test('lê a versão da imagem de perfil dos membros, com ausência e payload malformado', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		members: [
			{
				id: 'm1',
				user_id: 'u1',
				role: 'member',
				user: {
					email: 'ana@example.com',
					nome: 'Ana',
					imagem: { versao: '6f2a8c1e-0000-4000-8000-000000000001' }
				}
			},
			{
				id: 'm2',
				user_id: 'u2',
				role: 'member',
				user: { email: 'bia@example.com', nome: 'Bia', imagem: null }
			},
			{
				id: 'm3',
				user_id: 'u3',
				role: 'member',
				user: { email: 'caio@example.com', nome: 'Caio', imagem: { versao: 42 } }
			}
		]
	});

	expect(board?.members.map((member) => member.imagem)).toEqual([
		{ versao: '6f2a8c1e-0000-4000-8000-000000000001' },
		null,
		null
	]);
});

test('dono e membro publicam, viewer e estranho não', () => {
	const member = (userId: string, role: HomeBoard['members'][number]['role']) => ({
		id: `member-${userId}`,
		user_id: userId,
		role,
		email: `${userId}@example.com`,
		nome: null,
		imagem: null
	});
	const board: HomeBoard = {
		id: 'board',
		title: 'Projeto',
		description: null,
		owner_id: 'owner',
		columns: [],
		members: [member('member', 'member'), member('viewer', 'viewer')]
	};

	expect(canPublishInProject(board, 'owner')).toBe(true);
	expect(canPublishInProject(board, 'member')).toBe(true);
	expect(canPublishInProject(board, 'viewer')).toBe(false);
	expect(canPublishInProject(board, 'stranger')).toBe(false);
	expect(canPublishInProject(board, '')).toBe(false);
});

test('abre a Tarefa do deep link só quando ela pertence ao Quadro escolhido', () => {
	const board: HomeBoard = {
		id: 'board',
		title: 'Projeto',
		description: null,
		owner_id: 'owner',
		columns: [
			{
				id: 'todo',
				name: 'A fazer',
				status: 'todo',
				position: 0,
				tasks: [
					{
						id: 'task-1',
						column_id: 'todo',
						title: 'Tarefa',
						description: null,
						assignee_id: null,
						priority: 'medium',
						due_date: null,
						position: 0,
						moved_at: null,
						area: null,
						technologies: []
					}
				]
			}
		],
		members: []
	};

	expect(resolveDeepLinkTask(board, 'task-1')).toBe('task-1');
	expect(resolveDeepLinkTask(board, 'task-de-outro-quadro')).toBeNull();
	expect(resolveDeepLinkTask(board, null)).toBeNull();
	expect(resolveDeepLinkTask(null, 'task-1')).toBeNull();
});


test('lê área e tecnologias da tarefa no Quadro, aceitando ausência e payload inválido', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		columns: [
			{
				id: 'todo',
				name: 'A Fazer',
				status: 'todo',
				tasks: [
					{
						id: 't1',
						column_id: 'todo',
						title: 'Completa',
						area: { id: 'area-backend', name: 'Backend' },
						technologies: [
							{ id: 'tech-python', name: 'Python' },
							{ id: 'tech-spring', name: 'Spring' }
						]
					},
					{ id: 't2', column_id: 'todo', title: 'Sem classificação' },
					{
						id: 't3',
						column_id: 'todo',
						title: 'Área inválida',
						area: { id: 'area-sem-nome' },
						technologies: 'Python'
					},
					{
						id: 't4',
						column_id: 'todo',
						title: 'Tecnologias parcialmente inválidas',
						area: 'Backend',
						technologies: [
							{ id: 'tech-python', name: 'Python' },
							{ id: 'sem-nome' },
							{ name: 'Sem id' },
							null
						]
					}
				]
			}
		]
	});

	const tasks = board?.columns[0].tasks ?? [];
	expect(tasks[0].area).toEqual({ id: 'area-backend', name: 'Backend' });
	expect(tasks[0].technologies).toEqual([
		{ id: 'tech-python', name: 'Python' },
		{ id: 'tech-spring', name: 'Spring' }
	]);
	expect(tasks[1].area).toBeNull();
	expect(tasks[1].technologies).toEqual([]);
	expect(tasks[2].area).toBeNull();
	expect(tasks[2].technologies).toEqual([]);
	expect(tasks[3].area).toBeNull();
	expect(tasks[3].technologies).toEqual([{ id: 'tech-python', name: 'Python' }]);
});

test('resume o chip do cartão com área, até duas tecnologias e +N', () => {
	expect(taskChip({ area: null, technologies: [] })).toBeNull();
	expect(taskChip({ area: { id: 'a', name: 'Backend' }, technologies: [] })).toEqual({
		area: 'Backend',
		technologies: [],
		extra: 0,
		label: 'Área: Backend'
	});
	expect(
		taskChip({
			area: { id: 'a', name: 'Backend' },
			technologies: [
				{ id: 't1', name: 'Python' },
				{ id: 't2', name: 'Spring' },
				{ id: 't3', name: 'PostgreSQL' }
			]
		})
	).toEqual({
		area: 'Backend',
		technologies: ['Python', 'Spring'],
		extra: 1,
		label: 'Área: Backend; Tecnologias: Python, Spring e mais 1'
	});
	expect(
		taskChip({
			area: null,
			technologies: [
				{ id: 't1', name: 'Python' },
				{ id: 't2', name: 'Spring' }
			]
		})
	).toEqual({
		area: null,
		technologies: ['Python', 'Spring'],
		extra: 0,
		label: 'Tecnologias: Python, Spring'
	});
});
