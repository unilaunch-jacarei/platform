/**
 * Presença do próprio participante (GLOSSARY): indicador ao vivo do que ele
 * está fazendo na plataforma, derivado de dados reais (Ponto ativo + rota).
 *
 * Hierarquia: **Ponto ativo > atividade por rota**. Com Ponto ativo, a
 * descrição cita o Companion (é onde o tempo é contabilizado por Tarefa).
 * O seletor **Online / Focado / Invisível** vive em `localStorage` (ADR 0002,
 * item 6) e o backend guarda o mesmo estado em `GET/PATCH /usuarios/me/presenca`;
 * quando **Invisível**, a atividade não é exibida.
 */

export type PresencaPreference = 'online' | 'focado' | 'invisivel';

export type PresenceState = 'online' | 'focused' | 'invisible' | 'offline';

export const PRESENCA_STORAGE_KEY = 'unilaunch-presenca';

export const DEFAULT_PRESENCA: PresencaPreference = 'online';

type PresencaStorage = Pick<Storage, 'getItem' | 'setItem'>;

export type PresencaEnvironment = {
	storage?: PresencaStorage | null;
};

export type PresenceInput = {
	preference: PresencaPreference;
	activePonto: { boardTitle: string | null } | null;
	pathname: string;
};

export type DerivedPresence = {
	state: PresenceState;
	/** A atividade pode ser exibida (Invisível esconde). */
	visible: boolean;
	/** O que a pessoa está fazendo (Ponto ativo ou rota); null quando Invisível. */
	activity: string | null;
	/** Descrição extra: Companion quando há Ponto ativo; null caso contrário. */
	description: string | null;
};

function defaultStorage(): PresencaStorage | null {
	if (typeof localStorage === 'undefined') return null;
	return localStorage;
}

function resolveStorage(env: PresencaEnvironment): PresencaStorage | null {
	return env.storage === undefined ? defaultStorage() : env.storage;
}

function isPreference(value: unknown): value is PresencaPreference {
	return value === 'online' || value === 'focado' || value === 'invisivel';
}

/** Lê a preferência persistida; valor inválido/indisponível cai em online. */
export function getPresenca(env: PresencaEnvironment = {}): PresencaPreference {
	const storage = resolveStorage(env);
	if (!storage) return DEFAULT_PRESENCA;
	try {
		const stored = storage.getItem(PRESENCA_STORAGE_KEY);
		return isPreference(stored) ? stored : DEFAULT_PRESENCA;
	} catch {
		return DEFAULT_PRESENCA;
	}
}

/** Persiste a preferência de Presença e a devolve. */
export function setPresenca(
	preference: PresencaPreference,
	env: PresencaEnvironment = {}
): PresencaPreference {
	const storage = resolveStorage(env);
	try {
		storage?.setItem(PRESENCA_STORAGE_KEY, preference);
	} catch {
		// storage indisponível (modo privado/SSR): a escolha vale só na sessão.
	}
	return preference;
}

/** Rótulos do seletor de Presença (termos canônicos da UI). */
export const PRESENCA_OPTIONS: { value: PresencaPreference; label: string; hint: string }[] = [
	{ value: 'online', label: 'Online', hint: 'Mostra a sua atividade para as Conexões.' },
	{ value: 'focado', label: 'Focado', hint: 'Destaca que você está concentrado agora.' },
	{ value: 'invisivel', label: 'Invisível', hint: 'Esconde a sua atividade e o Ponto ativo.' }
];

/** Rótulo legível da preferência. */
export function presencaLabel(preference: PresencaPreference): string {
	return PRESENCA_OPTIONS.find((option) => option.value === preference)?.label ?? 'Online';
}

/** Frase curta do indicador (estado + atividade), sem nunca vazar Invisível. */
export function presencaStatusLabel(presence: DerivedPresence): string {
	if (!presence.visible) return 'Invisível';
	if (presence.activity) return presence.activity;
	return presence.state === 'focused' ? 'Focado' : 'Online';
}

/** Rota → atividade (frase neutra, sem inventar Ponto). */
export function activityFromPath(pathname: string): string {
	if (pathname === '/' || pathname === '') return 'Explorando o Início';
	if (pathname.startsWith('/projetos/')) {
		if (pathname.endsWith('/quadro')) return 'No Quadro do Projeto';
		if (pathname.endsWith('/metricas')) return 'Nas Métricas do Projeto';
		return 'No Projeto';
	}
	if (pathname.startsWith('/perfil')) return 'No Currículo Vivo';
	if (pathname.startsWith('/oportunidades')) return 'Explorando Oportunidades';
	if (pathname.startsWith('/auditoria')) return 'Na Auditoria de Evidências';
	return 'Explorando a UniLaunch';
}

/**
 * Deriva a Presença a partir de dados reais: **Ponto ativo > atividade por
 * rota**. Invisível esconde a atividade (e o Ponto); Focado mantém a
 * atividade com o estado "focado".
 */
export function derivePresence(input: PresenceInput): DerivedPresence {
	if (input.preference === 'invisivel') {
		return { state: 'invisible', visible: false, activity: null, description: null };
	}

	if (input.activePonto) {
		const boardTitle = input.activePonto.boardTitle?.trim() || null;
		return {
			// Ponto ativo ⇒ Focado, venha a preferência Online ou Focado.
			state: 'focused',
			visible: true,
			activity: boardTitle ? `Trabalhando em ${boardTitle}` : 'Trabalhando no Ponto',
			description: boardTitle
				? `Companion — Ponto ativo em ${boardTitle}`
				: 'Companion — Ponto ativo'
		};
	}

	return {
		state: input.preference === 'focado' ? 'focused' : 'online',
		visible: true,
		activity: activityFromPath(input.pathname),
		description: null
	};
}

/** Lê o estado vindo de `GET/PATCH /api/v1/usuarios/me/presenca`. */
export function parsePresenca(payload: unknown): PresencaPreference | null {
	if (!payload || typeof payload !== 'object') return null;
	const estado = (payload as Record<string, unknown>).estado;
	return isPreference(estado) ? estado : null;
}

/** Corpo do PATCH para salvar a preferência no backend. */
export function presencaPayload(preference: PresencaPreference): { estado: PresencaPreference } {
	return { estado: preference };
}

export type PresencaPublicState = 'online' | 'focado' | 'offline';

/** Item retornado por `GET /api/v1/presenca/ativos` (nunca contém e-mail). */
export type PresencaAtivo = {
	usuario_id: string;
	nome: string;
	papel_conta: string;
	estado: PresencaPublicState;
	ativo: boolean;
	atividade: string | null;
	projeto_id: string | null;
	projeto_titulo: string | null;
	visto_em: string | null;
	seguindo: boolean;
	me_segue: boolean;
	colega: boolean;
};

function isPublicState(value: unknown): value is PresencaPublicState {
	return value === 'online' || value === 'focado' || value === 'offline';
}

/** Converte o estado público do backend para o token visual de `PresenceDot`/`Avatar`. */
export function presencaPublicToDotState(estado: PresencaPublicState): PresenceState {
	if (estado === 'focado') return 'focused';
	if (estado === 'online') return 'online';
	return 'offline';
}

/** Valida de forma defensiva a resposta de `GET /api/v1/presenca/ativos`. */
export function parsePresencaAtivos(payload: unknown): PresencaAtivo[] {
	if (!Array.isArray(payload)) return [];
	return payload.flatMap((item) => {
		if (!item || typeof item !== 'object') return [];
		const r = item as Record<string, unknown>;
		if (typeof r.usuario_id !== 'string' || typeof r.nome !== 'string') return [];
		const estado: PresencaPublicState = isPublicState(r.estado) ? r.estado : 'offline';
		const ativo = r.ativo === true && estado !== 'offline';
		return [
			{
				usuario_id: r.usuario_id,
				nome: r.nome.trim() || 'Participante',
				papel_conta: typeof r.papel_conta === 'string' ? r.papel_conta : 'desenvolvedor',
				estado: ativo ? estado : 'offline',
				ativo,
				atividade: ativo && typeof r.atividade === 'string' ? r.atividade : null,
				projeto_id: ativo && typeof r.projeto_id === 'string' ? r.projeto_id : null,
				projeto_titulo: ativo && typeof r.projeto_titulo === 'string' ? r.projeto_titulo : null,
				visto_em: ativo && typeof r.visto_em === 'string' ? r.visto_em : null,
				seguindo: r.seguindo === true,
				me_segue: r.me_segue === true,
				colega: r.colega === true
			}
		];
	});
}

/** Indexa a lista de presença por `usuario_id` para lookup O(1) no Time do projeto. */
export function indexPresencaPorUsuario(ativos: PresencaAtivo[]): Record<string, PresencaAtivo> {
	const index: Record<string, PresencaAtivo> = {};
	for (const item of ativos) {
		index[item.usuario_id] = item;
	}
	return index;
}
