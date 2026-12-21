import { expect, test } from 'bun:test';
import {
	buildOportunidadesHref,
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
	expect(sectionFromPath('/oportunidades')).toBe('oportunidades');
	expect(sectionFromPath('/auditoria/evidencias')).toBe('auditoria');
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
