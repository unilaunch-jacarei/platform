import { expect, test } from 'bun:test';
import {
	activeBoardFilterCount,
	boardFilterOptions,
	boardFiltersQuery,
	boardHrefWithFilters,
	boardResponsibleOptions,
	countBoardTasks,
	emptyBoardFilters,
	filterBoardColumns,
	hasActiveBoardFilters,
	isBoardFilterResultEmpty,
	normalizeSearchText,
	parseBoardFilters,
	sanitizeBoardFilters,
	taskMatchesBoardFilters,
	toggleFilterValue,
	type BoardFilters
} from './board-filters';
import type { HomeColumn, HomeMember, HomeTask } from './boards';

const USER_A = '11111111-1111-4111-8111-111111111111';
const USER_B = '22222222-2222-4222-8222-222222222222';
const AREA_1 = '33333333-3333-4333-8333-333333333333';
const AREA_2 = '44444444-4444-4444-8444-444444444444';
const AREA_3 = '55555555-5555-4555-8555-555555555555';
const TECH_1 = '66666666-6666-4666-8666-666666666666';
const TECH_2 = '77777777-7777-4777-8777-777777777777';

type TaskInput = Partial<Omit<HomeTask, 'area' | 'technologies'>> & {
	area?: HomeTask['area'];
	technologies?: HomeTask['technologies'];
};

function tarefa(overrides: TaskInput = {}): HomeTask {
	return {
		id: 't1',
		column_id: 'todo',
		title: 'Tarefa',
		description: null,
		assignee_id: null,
		priority: 'medium',
		due_date: null,
		position: 0,
		moved_at: null,
		area: null,
		technologies: [],
		...overrides
	};
}

function filtros(overrides: Partial<BoardFilters>): BoardFilters {
	return { ...emptyBoardFilters(), ...overrides };
}

test('normaliza busca sem acentos e maiúsculas', () => {
	expect(normalizeSearchText('Revisão de API')).toBe('revisao de api');
	expect(normalizeSearchText('  AÇÃO  ')).toBe('acao');
});

test('busca em título e descrição ignorando acentos e maiúsculas', () => {
	const porTitulo = tarefa({ title: 'Revisão do contrato', description: null });
	const porDescricao = tarefa({ title: 'Ajustar endpoint', description: 'Fazer REVISÃO de erros' });
	const outra = tarefa({ title: 'Publicar release', description: 'Sem relação' });

	expect(taskMatchesBoardFilters(porTitulo, filtros({ q: 'revisao' }), null)).toBe(true);
	expect(taskMatchesBoardFilters(porDescricao, filtros({ q: 'Revisão' }), null)).toBe(true);
	expect(taskMatchesBoardFilters(outra, filtros({ q: 'revisao' }), null)).toBe(false);
	expect(taskMatchesBoardFilters(outra, filtros({ q: '   ' }), null)).toBe(true);
});

test('filtra responsável em todas, minhas, sem responsável e uma pessoa', () => {
	const minha = tarefa({ assignee_id: 'u1' });
	const deOutro = tarefa({ assignee_id: 'u2' });
	const semDono = tarefa({ assignee_id: null });

	expect(taskMatchesBoardFilters(minha, filtros({ resp: '' }), 'u1')).toBe(true);
	expect(taskMatchesBoardFilters(semDono, filtros({ resp: '' }), 'u1')).toBe(true);

	expect(taskMatchesBoardFilters(minha, filtros({ resp: 'me' }), 'u1')).toBe(true);
	expect(taskMatchesBoardFilters(deOutro, filtros({ resp: 'me' }), 'u1')).toBe(false);
	expect(taskMatchesBoardFilters(semDono, filtros({ resp: 'me' }), 'u1')).toBe(false);
	expect(taskMatchesBoardFilters(minha, filtros({ resp: 'me' }), null)).toBe(false);

	expect(taskMatchesBoardFilters(semDono, filtros({ resp: 'none' }), 'u1')).toBe(true);
	expect(taskMatchesBoardFilters(minha, filtros({ resp: 'none' }), 'u1')).toBe(false);
	expect(taskMatchesBoardFilters(deOutro, filtros({ resp: 'none' }), 'u1')).toBe(false);

	expect(taskMatchesBoardFilters(deOutro, filtros({ resp: 'u2' }), 'u1')).toBe(true);
	expect(taskMatchesBoardFilters(minha, filtros({ resp: 'u2' }), 'u1')).toBe(false);
	expect(taskMatchesBoardFilters(semDono, filtros({ resp: 'u2' }), 'u1')).toBe(false);
});

test('combina por OU dentro de área, tecnologia e prioridade', () => {
	const classificada = tarefa({
		area: { id: 'area-backend', name: 'Backend' },
		technologies: [
			{ id: 'tech-python', name: 'Python' },
			{ id: 'tech-postgres', name: 'PostgreSQL' }
		],
		priority: 'high'
	});

	expect(
		taskMatchesBoardFilters(
			classificada,
			filtros({ area: ['area-frontend', 'area-backend'] }),
			null
		)
	).toBe(true);
	expect(taskMatchesBoardFilters(classificada, filtros({ area: ['area-frontend'] }), null)).toBe(
		false
	);
	expect(
		taskMatchesBoardFilters(
			classificada,
			filtros({ tec: ['tech-spring', 'tech-postgres'] }),
			null
		)
	).toBe(true);
	expect(taskMatchesBoardFilters(classificada, filtros({ tec: ['tech-spring'] }), null)).toBe(false);
	expect(taskMatchesBoardFilters(classificada, filtros({ prio: ['low', 'high'] }), null)).toBe(
		true
	);
	expect(taskMatchesBoardFilters(classificada, filtros({ prio: ['low', 'urgent'] }), null)).toBe(
		false
	);
	expect(
		taskMatchesBoardFilters(tarefa({ area: null }), filtros({ area: ['area-backend'] }), null)
	).toBe(false);
	expect(taskMatchesBoardFilters(tarefa(), filtros({ tec: ['tech-python'] }), null)).toBe(false);
});

test('combina campos diferentes por E', () => {
	const completa = tarefa({
		title: 'Revisão da API',
		description: 'Contrato do backend',
		assignee_id: 'u1',
		area: { id: 'area-backend', name: 'Backend' },
		technologies: [{ id: 'tech-python', name: 'Python' }],
		priority: 'high'
	});
	const todos = filtros({
		q: 'revisao',
		resp: 'me',
		area: ['area-backend', 'area-frontend'],
		tec: ['tech-python', 'tech-spring'],
		prio: ['high', 'urgent']
	});

	expect(taskMatchesBoardFilters(completa, todos, 'u1')).toBe(true);
	expect(taskMatchesBoardFilters({ ...completa, title: 'Outro assunto' }, todos, 'u1')).toBe(false);
	expect(taskMatchesBoardFilters({ ...completa, assignee_id: 'u2' }, todos, 'u1')).toBe(false);
	expect(
		taskMatchesBoardFilters({ ...completa, area: { id: 'area-produto', name: 'Produto' } }, todos, 'u1')
	).toBe(false);
	expect(taskMatchesBoardFilters({ ...completa, technologies: [] }, todos, 'u1')).toBe(false);
	expect(taskMatchesBoardFilters({ ...completa, priority: 'low' }, todos, 'u1')).toBe(false);
});

test('filtra colunas preservando a ordem e a contagem por coluna', () => {
	const colunas: HomeColumn[] = [
		{
			id: 'todo',
			name: 'A Fazer',
			status: 'todo',
			position: 0,
			tasks: [
				tarefa({ id: 't1', title: 'Backend alta', area: { id: 'a-back', name: 'Backend' }, priority: 'high' }),
				tarefa({ id: 't2', title: 'Frontend baixa', area: { id: 'a-front', name: 'Frontend' }, priority: 'low' })
			]
		},
		{
			id: 'done',
			name: 'Concluído',
			status: 'done',
			position: 1,
			tasks: [tarefa({ id: 't3', title: 'Backend concluída', area: { id: 'a-back', name: 'Backend' }, priority: 'high' })]
		}
	];

	const filtradas = filterBoardColumns(
		colunas,
		filtros({ area: ['a-back'], prio: ['high'] }),
		null
	);

	expect(filtradas.map((column) => column.id)).toEqual(['todo', 'done']);
	expect(filtradas.map((column) => column.tasks.map((task) => task.id))).toEqual([['t1'], ['t3']]);
	expect(filtradas.map((column) => column.tasks.length)).toEqual([1, 1]);
	expect(countBoardTasks(filtradas)).toBe(2);
	expect(countBoardTasks(colunas)).toBe(3);
	expect(colunas[0].tasks).toHaveLength(2);
});

test('deriva opções de área e tecnologia das tarefas sem duplicar', () => {
	const colunas: HomeColumn[] = [
		{
			id: 'todo',
			name: 'A Fazer',
			status: 'todo',
			position: 0,
			tasks: [
				tarefa({
					area: { id: 'a-front', name: 'Frontend' },
					technologies: [
						{ id: 't-svelte', name: 'Svelte' },
						{ id: 't-ts', name: 'TypeScript' }
					]
				}),
				tarefa({
					area: { id: 'a-back', name: 'Backend' },
					technologies: [{ id: 't-ts', name: 'TypeScript' }]
				}),
				tarefa({ area: { id: 'a-front', name: 'Frontend' } })
			]
		}
	];

	expect(boardFilterOptions(colunas)).toEqual({
		areas: [
			{ id: 'a-back', name: 'Backend' },
			{ id: 'a-front', name: 'Frontend' }
		],
		technologies: [
			{ id: 't-svelte', name: 'Svelte' },
			{ id: 't-ts', name: 'TypeScript' }
		]
	});
});

test('reconhece filtros ativos e o estado vazio do quadro filtrado', () => {
	const colunas: HomeColumn[] = [
		{
			id: 'todo',
			name: 'A Fazer',
			status: 'todo',
			position: 0,
			tasks: [tarefa({ id: 't1', title: 'Backend', area: { id: 'a-back', name: 'Backend' } })]
		}
	];

	expect(hasActiveBoardFilters(emptyBoardFilters())).toBe(false);
	expect(hasActiveBoardFilters(filtros({ q: '   ' }))).toBe(false);
	expect(hasActiveBoardFilters(filtros({ q: 'revisao' }))).toBe(true);
	expect(hasActiveBoardFilters(filtros({ resp: 'me' }))).toBe(true);
	expect(hasActiveBoardFilters(filtros({ area: ['a-back'] }))).toBe(true);
	expect(hasActiveBoardFilters(filtros({ tec: ['t-python'] }))).toBe(true);
	expect(hasActiveBoardFilters(filtros({ prio: ['high'] }))).toBe(true);
	expect(activeBoardFilterCount(emptyBoardFilters())).toBe(0);
	expect(
		activeBoardFilterCount(
			filtros({ q: 'x', resp: 'me', area: ['a'], tec: ['t'], prio: ['high'] })
		)
	).toBe(5);

	const vazio = filtros({ q: 'inexistente' });
	expect(isBoardFilterResultEmpty(filterBoardColumns(colunas, vazio, null), vazio)).toBe(true);
	const comResultado = filtros({ q: 'backend' });
	expect(
		isBoardFilterResultEmpty(filterBoardColumns(colunas, comResultado, null), comResultado)
	).toBe(false);
	expect(isBoardFilterResultEmpty(colunas, emptyBoardFilters())).toBe(false);
});

test('lê filtros da URL aceitando repetição, vírgula e ausência', () => {
	const lidos = parseBoardFilters(
		`?q=Revis%C3%A3o&resp=me&area=${AREA_1}&area=${AREA_2},${AREA_3}&tec=${TECH_1}&prio=high,urgent,banana,high&desconhecido=x`
	);
	expect(lidos).toEqual({
		q: 'Revisão',
		resp: 'me',
		area: [AREA_1, AREA_2, AREA_3],
		tec: [TECH_1],
		prio: ['high', 'urgent']
	});

	expect(parseBoardFilters(new URLSearchParams('resp=all&prio=banana'))).toEqual(
		emptyBoardFilters()
	);
	expect(parseBoardFilters(`resp=none&q=%20%20&area=,${AREA_1},${AREA_1}`)).toEqual(
		filtros({ resp: 'none', area: [AREA_1] })
	);
	expect(parseBoardFilters(`resp=${USER_B}`)).toEqual(filtros({ resp: USER_B }));
	expect(parseBoardFilters(`resp=${USER_B.toUpperCase()}`)).toEqual(filtros({ resp: USER_B }));
});

test('descarta responsável, área, tecnologia e prioridade inválidos da URL', () => {
	expect(parseBoardFilters('resp=foo&area=lixo&tec=lixo&prio=banana')).toEqual(
		emptyBoardFilters()
	);
	expect(
		parseBoardFilters(
			`?q=Revisão&resp=foo&area=${AREA_1},lixo&tec=${TECH_1},lixo&prio=high,foo`
		)
	).toEqual(filtros({ q: 'Revisão', area: [AREA_1], tec: [TECH_1], prio: ['high'] }));
});

test('remove filtros que não existem no quadro e mantém os presentes', () => {
	const lidos = filtros({
		q: 'x',
		resp: USER_B,
		area: [AREA_1, AREA_2],
		tec: [TECH_1],
		prio: ['high']
	});

	expect(
		sanitizeBoardFilters(lidos, { memberIds: [USER_A], areaIds: [AREA_1], technologyIds: [] })
	).toEqual(filtros({ q: 'x', area: [AREA_1], prio: ['high'] }));
	expect(
		sanitizeBoardFilters(filtros({ resp: 'me', area: [AREA_1] }), {
			memberIds: [],
			areaIds: [AREA_1],
			technologyIds: []
		})
	).toEqual(filtros({ resp: 'me', area: [AREA_1] }));
	expect(
		sanitizeBoardFilters(filtros({ resp: 'none', tec: [TECH_1] }), {
			memberIds: [],
			areaIds: [],
			technologyIds: [TECH_1]
		})
	).toEqual(filtros({ resp: 'none', tec: [TECH_1] }));
});

test('escreve os filtros canônicos e faz ida e volta com a leitura', () => {
	const originais = filtros({
		q: ' Revisão ',
		resp: 'me',
		area: [AREA_1, AREA_2, AREA_1],
		tec: [TECH_1],
		prio: ['high', 'urgent', 'high']
	});
	const query = boardFiltersQuery(originais);

	expect(query).toBe(
		`q=Revis%C3%A3o&resp=me&area=${AREA_1}&area=${AREA_2}&tec=${TECH_1}&prio=high&prio=urgent`
	);
	expect(boardFiltersQuery(emptyBoardFilters())).toBe('');
	expect(boardFiltersQuery(filtros({ q: '  ', resp: 'all', prio: [] }))).toBe('');
	expect(
		boardFiltersQuery(filtros({ resp: 'foo', area: ['lixo'], tec: ['lixo'], prio: ['high'] }))
	).toBe('prio=high');
	expect(parseBoardFilters(query)).toEqual({
		q: 'Revisão',
		resp: 'me',
		area: [AREA_1, AREA_2],
		tec: [TECH_1],
		prio: ['high', 'urgent']
	});
});

test('monta a URL preservando o quadro e a tarefa e removendo filtros antigos', () => {
	const comFiltros = boardHrefWithFilters('/?board=b1&task=t1&q=antigo&area=lixo', {
		q: 'revisao',
		resp: USER_B,
		area: [AREA_1, AREA_2],
		tec: [],
		prio: ['high']
	});

	expect(comFiltros).toBe(
		`/?board=b1&task=t1&q=revisao&resp=${USER_B}&area=${AREA_1}&area=${AREA_2}&prio=high`
	);
	expect(boardHrefWithFilters(comFiltros, emptyBoardFilters())).toBe('/?board=b1&task=t1');
	expect(
		boardHrefWithFilters('https://unilaunch.org/?board=b1', filtros({ q: 'x' }))
	).toBe('https://unilaunch.org/?board=b1&q=x');
	expect(boardHrefWithFilters('/', filtros({ resp: 'none' }))).toBe('/?resp=none');
});

test('inclui e remove um valor no filtro sem duplicar', () => {
	expect(toggleFilterValue([], 'high', true)).toEqual(['high']);
	expect(toggleFilterValue(['high'], 'high', true)).toEqual(['high']);
	expect(toggleFilterValue(['low', 'high'], 'urgent', true)).toEqual(['low', 'high', 'urgent']);
	expect(toggleFilterValue(['low', 'high'], 'low', false)).toEqual(['high']);
	expect(toggleFilterValue(['high'], 'low', false)).toEqual(['high']);
});

test('lista só responsáveis atribuíveis e preserva a pessoa selecionada', () => {
	const membros: HomeMember[] = [
		{ id: 'm1', user_id: USER_A, role: 'viewer', email: 'viewer@example.com', nome: 'Vera', imagem: null },
		{ id: 'm2', user_id: USER_B, role: 'member', email: 'bruno@example.com', nome: 'Bruno', imagem: null },
		{ id: 'm3', user_id: AREA_1, role: 'owner', email: 'ana@example.com', nome: 'Ana', imagem: null }
	];

	expect(boardResponsibleOptions(membros, '')).toEqual([
		{ value: AREA_1, label: 'Ana' },
		{ value: USER_B, label: 'Bruno' }
	]);
	expect(boardResponsibleOptions(membros, 'me')).toEqual([
		{ value: AREA_1, label: 'Ana' },
		{ value: USER_B, label: 'Bruno' }
	]);
	expect(boardResponsibleOptions(membros, 'none')).toEqual([
		{ value: AREA_1, label: 'Ana' },
		{ value: USER_B, label: 'Bruno' }
	]);
	expect(boardResponsibleOptions(membros, TECH_1)).toEqual([
		{ value: AREA_1, label: 'Ana' },
		{ value: USER_B, label: 'Bruno' },
		{ value: TECH_1, label: 'Pessoa não listada neste quadro' }
	]);
});
