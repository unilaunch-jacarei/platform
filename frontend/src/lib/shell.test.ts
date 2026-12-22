import { expect, test } from 'bun:test';
import {
	buildOportunidadesHref,
	buildPresencaHeartbeat,
	isShellNavActive,
	isShellRoute,
	landingPathForBoard,
	resolveBoardSection,
	sectionFromPath,
	sectionTabHref
} from './shell';

test('resolve a seção do Projeto a partir do pathname', () => {
	expect(sectionFromPath('/projetos/abc')).toBe('projeto');
	expect(sectionFromPath('/projetos/abc/quadro')).toBe('quadro');
	expect(sectionFromPath('/projetos/abc/metricas')).toBe('metricas');
	expect(sectionFromPath('/')).toBe('inicio');
	expect(sectionFromPath('/perfil')).toBe('perfil');
	expect(sectionFromPath('/pessoas/user-1')).toBe('pessoas');
	expect(sectionFromPath('/oportunidades')).toBe('oportunidades');
	expect(sectionFromPath('/auditoria/evidencias')).toBe('auditoria');
	expect(sectionFromPath('/badges')).toBe('badges');
	expect(sectionFromPath('/badges/')).toBe('badges');
	expect(sectionFromPath('/badges?aba=minhas')).toBe('badges');
	expect(sectionFromPath('/loja')).toBe('loja');
	expect(sectionFromPath('/loja/')).toBe('loja');
});

test('detecta o item de navegação ativo preservando o Início sem Projeto', () => {
	expect(isShellNavActive('inicio', 'inicio', null)).toBe(true);
	expect(isShellNavActive('inicio', 'inicio', 'board-1')).toBe(false);
	expect(isShellNavActive('badges', 'badges', null)).toBe(true);
	expect(isShellNavActive('loja', 'loja', null)).toBe(true);
	expect(isShellNavActive('loja', 'badges', null)).toBe(false);
	expect(isShellNavActive('perfil', 'perfil', null)).toBe(true);
});

test('identifica rotas que devem renderizar o shell autenticado', () => {
	expect(isShellRoute('/')).toBe(true);
	expect(isShellRoute('/projetos')).toBe(true);
	expect(isShellRoute('/projetos/abc')).toBe(true);
	expect(isShellRoute('/projetos/abc/quadro')).toBe(true);
	expect(isShellRoute('/projetos/abc/metricas')).toBe(true);
	expect(isShellRoute('/perfil')).toBe(true);
	expect(isShellRoute('/pessoas/user-1')).toBe(true);
	expect(isShellRoute('/oportunidades')).toBe(true);
	expect(isShellRoute('/auditoria/evidencias')).toBe(true);
	expect(isShellRoute('/badges')).toBe(true);
	expect(isShellRoute('/loja')).toBe(true);

	expect(isShellRoute('/login')).toBe(false);
	expect(isShellRoute('/login/')).toBe(false);
	expect(isShellRoute('/cadastro')).toBe(false);
	expect(isShellRoute('/recuperar-senha')).toBe(false);
	expect(isShellRoute('/reset-password')).toBe(false);
	expect(isShellRoute('/reset-password/token-123')).toBe(false);
	expect(isShellRoute('/captura-lead')).toBe(false);
	expect(isShellRoute('/politica-privacidade')).toBe(false);
	expect(isShellRoute('/playground')).toBe(false);
	expect(isShellRoute('/playground/design')).toBe(false);
});

test('monta payload leve de heartbeat de Presença priorizando Ponto ativo', () => {
	expect(
		buildPresencaHeartbeat({
			pathname: '/',
			activePonto: { boardId: 'board-9', boardTitle: 'Portal ONG' }
		})
	).toEqual({
		atividade: 'Trabalhando em Portal ONG',
		projeto_id: 'board-9'
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/projetos/board-1/quadro',
			activePonto: { boardId: 'board-1', boardTitle: null }
		})
	).toEqual({
		atividade: 'Trabalhando no Ponto',
		projeto_id: 'board-1'
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/projetos/board-2/quadro',
			activePonto: null
		})
	).toEqual({
		atividade: 'No Quadro',
		projeto_id: 'board-2'
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/projetos/board-2/metricas',
			activePonto: null
		})
	).toEqual({
		atividade: 'Nas Métricas',
		projeto_id: 'board-2'
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/',
			activePonto: null
		})
	).toEqual({
		atividade: 'No Início',
		projeto_id: null
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/oportunidades',
			activePonto: null
		})
	).toEqual({
		atividade: 'Explorando Oportunidades',
		projeto_id: null
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/perfil',
			activePonto: null
		})
	).toEqual({
		atividade: 'No Currículo Vivo',
		projeto_id: null
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/pessoas/abc',
			activePonto: null
		})
	).toEqual({
		atividade: 'Vendo um Currículo Vivo',
		projeto_id: null
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/badges',
			activePonto: null
		})
	).toEqual({
		atividade: 'Nas Badges',
		projeto_id: null
	});

	expect(
		buildPresencaHeartbeat({
			pathname: '/loja',
			activePonto: null
		})
	).toEqual({
		atividade: 'Na Loja',
		projeto_id: null
	});
});

test('rota do Projeto abre em Quadro para Gerente/Desenvolvedor e Métricas para Cliente', () => {
	expect(landingPathForBoard('abc', 'gerente')).toBe('/projetos/abc/quadro');
	expect(landingPathForBoard('abc', 'desenvolvedor')).toBe('/projetos/abc/quadro');
	expect(landingPathForBoard('abc', 'cliente')).toBe('/projetos/abc/metricas');
	expect(landingPathForBoard('abc', 'gerente', 'quadro')).toBe('/projetos/abc/quadro');
	expect(landingPathForBoard('abc', 'cliente', 'quadro')).toBe('/projetos/abc/metricas');
});

test('Cliente nunca acessa a seção Quadro; Gerente/Desenvolvedor pode abrir Métricas', () => {
	expect(resolveBoardSection('quadro', 'gerente')).toBe('quadro');
	expect(resolveBoardSection('quadro', 'desenvolvedor')).toBe('quadro');
	expect(resolveBoardSection('quadro', 'cliente')).toBe('metricas');
	expect(resolveBoardSection('metricas', 'cliente')).toBe('metricas');
	expect(resolveBoardSection('metricas', 'gerente')).toBe('metricas');
});

test('monta o link das seções do Projeto e preserva a Tarefa aberta', () => {
	expect(sectionTabHref('abc', 'quadro')).toBe('/projetos/abc/quadro');
	expect(sectionTabHref('abc', 'metricas')).toBe('/projetos/abc/metricas');
	expect(sectionTabHref('abc', 'quadro', 'task-1')).toBe('/projetos/abc/quadro?tarefa=task-1');
});

test('link para Oportunidades preserva o Projeto selecionado', () => {
	expect(buildOportunidadesHref(null)).toBe('/oportunidades');
	expect(buildOportunidadesHref('abc')).toBe('/oportunidades?projeto=abc');
});
