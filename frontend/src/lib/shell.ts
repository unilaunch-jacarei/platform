import type { PapelConta } from './papel-conta.ts';

/**
 * Navegação social (ADR 0002): shell de 3 zonas, rotas e seções do Projeto.
 * Funções puras usadas pelo layout e pelas rotas para decidir a seção ativa,
 * o destino de `/projetos/{id}` e os links de navegação.
 */

export type ShellSection =
	| 'inicio'
	| 'perfil'
	| 'pessoas'
	| 'oportunidades'
	| 'auditoria'
	| 'projeto'
	| 'quadro'
	| 'metricas';

export type BoardSection = 'quadro' | 'metricas';

const PUBLIC_ROUTE_PREFIXES = [
	'/login',
	'/cadastro',
	'/recuperar-senha',
	'/reset-password',
	'/captura-lead',
	'/politica-privacidade',
	'/playground'
];

/**
 * Indica se o pathname pode exibir o shell autenticado. Rotas públicas de
 * autenticação, captura de leads, política e playground nunca mostram o shell.
 */
export function isShellRoute(pathname: string): boolean {
	return !PUBLIC_ROUTE_PREFIXES.some(
		(prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
	);
}

export function sectionFromPath(pathname: string): ShellSection {
	if (pathname === '/projetos' || pathname === '/projetos/') return 'inicio';
	if (pathname.startsWith('/projetos/')) {
		if (pathname.endsWith('/quadro')) return 'quadro';
		if (pathname.endsWith('/metricas')) return 'metricas';
		return 'projeto';
	}
	if (pathname === '/perfil' || pathname.startsWith('/perfil/')) return 'perfil';
	if (pathname === '/pessoas' || pathname.startsWith('/pessoas/')) return 'pessoas';
	if (pathname === '/oportunidades' || pathname.startsWith('/oportunidades/')) {
		return 'oportunidades';
	}
	if (pathname === '/auditoria' || pathname.startsWith('/auditoria/')) return 'auditoria';
	return 'inicio';
}

export type PresencaHeartbeatInput = {
	pathname: string;
	activePonto: { boardId: string; boardTitle: string | null } | null;
};

export type PresencaHeartbeatPayload = {
	atividade: string;
	projeto_id: string | null;
};

const PROJECT_PATH_PATTERN = /^\/projetos\/([^/]+)/;

/** Extrai o `boardId` de `/projetos/{id}...` ou null. */
export function projectIdFromPath(pathname: string): string | null {
	const match = PROJECT_PATH_PATTERN.exec(pathname);
	return match ? decodeURIComponent(match[1]) : null;
}

/**
 * Deriva o payload leve de `POST /api/presenca/ping` com rótulo humano curto.
 * Ponto ativo sempre vence a rota atual.
 */
export function buildPresencaHeartbeat(input: PresencaHeartbeatInput): PresencaHeartbeatPayload {
	if (input.activePonto) {
		const title = input.activePonto.boardTitle?.trim() || null;
		return {
			atividade: title ? `Trabalhando em ${title}` : 'Trabalhando no Ponto',
			projeto_id: input.activePonto.boardId
		};
	}

	const boardId = projectIdFromPath(input.pathname);
	const section = sectionFromPath(input.pathname);

	if (section === 'quadro') return { atividade: 'No Quadro', projeto_id: boardId };
	if (section === 'metricas') return { atividade: 'Nas Métricas', projeto_id: boardId };
	if (section === 'projeto') return { atividade: 'No Projeto', projeto_id: boardId };
	if (section === 'oportunidades') {
		return { atividade: 'Explorando Oportunidades', projeto_id: null };
	}
	if (section === 'perfil') return { atividade: 'No Currículo Vivo', projeto_id: null };
	if (section === 'pessoas') return { atividade: 'Vendo um Currículo Vivo', projeto_id: null };
	if (section === 'auditoria') return { atividade: 'Na Auditoria', projeto_id: null };
	return { atividade: 'No Início', projeto_id: null };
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
