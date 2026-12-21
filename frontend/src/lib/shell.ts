import type { PapelConta } from './papel-conta.ts';

/**
 * Navegação social (ADR 0002): shell de 3 zonas, rotas e seções do Projeto.
 * Funções puras usadas pelo layout e pelas rotas para decidir a seção ativa,
 * o destino de `/projetos/{id}` e os links de navegação.
 */

export type ShellSection =
	| 'inicio'
	| 'perfil'
	| 'oportunidades'
	| 'auditoria'
	| 'projeto'
	| 'quadro'
	| 'metricas';

export type BoardSection = 'quadro' | 'metricas';

export function sectionFromPath(pathname: string): ShellSection {
	if (pathname === '/projetos' || pathname === '/projetos/') return 'inicio';
	if (pathname.startsWith('/projetos/')) {
		if (pathname.endsWith('/quadro')) return 'quadro';
		if (pathname.endsWith('/metricas')) return 'metricas';
		return 'projeto';
	}
	if (pathname === '/perfil' || pathname.startsWith('/perfil/')) return 'perfil';
	if (pathname === '/oportunidades' || pathname.startsWith('/oportunidades/')) {
		return 'oportunidades';
	}
	if (pathname === '/auditoria' || pathname.startsWith('/auditoria/')) return 'auditoria';
	return 'inicio';
}

/**
 * Destino de `/projetos/{id}`: Quadro para Gerente/Desenvolvedor e Métricas
 * para Cliente. Com `requested` (ex.: link direto para o Quadro), o Cliente
 * ainda cai em Métricas.
 */
export function landingPathForBoard(
	boardId: string,
	papelConta: PapelConta,
	requested?: BoardSection
): string {
	const section = resolveBoardSection(requested ?? 'quadro', papelConta);
	return `/projetos/${encodeURIComponent(boardId)}/${section}`;
}

/** Seção permitida para o papel de conta (Cliente nunca altera o Quadro). */
export function resolveBoardSection(section: BoardSection, papelConta: PapelConta): BoardSection {
	if (section === 'quadro' && papelConta === 'cliente') return 'metricas';
	return section;
}

export function sectionTabHref(
	boardId: string,
	section: BoardSection,
	taskId?: string | null
): string {
	const base = `/projetos/${encodeURIComponent(boardId)}/${section}`;
	return taskId ? `${base}?tarefa=${encodeURIComponent(taskId)}` : base;
}

export function buildOportunidadesHref(boardId: string | null): string {
	return boardId ? `/oportunidades?projeto=${encodeURIComponent(boardId)}` : '/oportunidades';
}
