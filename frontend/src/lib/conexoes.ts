/**
 * Conexões (Conexão): vínculo social assimétrico (estilo Bluesky).
 *
 * Qualquer membro segue outro sem aprovação; colegas de Projeto são conexões
 * naturais, derivadas da lista de membros dos Projetos que participo. Não há
 * pedido de aprovação nem "aceitar".
 */

export const CONEXOES_DEPENDENCY = 'app:conexoes';

export type ConexaoUsuario = {
	id: string;
	email: string;
	nome: string | null;
};

export type ConexoesResumo = {
	seguindo: ConexaoUsuario[];
	seguidores: ConexaoUsuario[];
	colegas: ConexaoUsuario[];
};

export type ConexaoEstado = {
	id: string;
	email: string;
	nome: string | null;
	seguindo: boolean;
	me_segue: boolean;
	colegas: boolean;
};

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function parseUsuario(payload: unknown): ConexaoUsuario | null {
	const user = asRecord(payload);
	if (!user || typeof user.id !== 'string' || typeof user.email !== 'string') return null;
	return {
		id: user.id,
		email: user.email,
		nome: typeof user.nome === 'string' ? user.nome : null
	};
}

function parseList(payload: unknown): ConexaoUsuario[] | null {
	if (!Array.isArray(payload)) return null;
	return payload
		.map(parseUsuario)
		.filter((u): u is ConexaoUsuario => u !== null);
}

/** Monta o resumo de Conexões do `GET /api/v1/usuarios/me/conexoes`. */
export function parseConexoes(payload: unknown): ConexoesResumo | null {
	const body = asRecord(payload);
	if (!body) return null;
	const seguindo = parseList(body.seguindo);
	const seguidores = parseList(body.seguidores);
	const colegas = parseList(body.colegas);
	if (!seguindo || !seguidores || !colegas) return null;
	return { seguindo, seguidores, colegas };
}

/** Monta o estado de vínculo do `GET/POST /api/v1/usuarios/{id}/seguir` e `GET .../conexoes`. */
export function parseConexaoEstado(payload: unknown): ConexaoEstado | null {
	const body = asRecord(payload);
	if (!body) return null;
	const usuario = parseUsuario(body.usuario);
	if (!usuario) return null;
	return {
		...usuario,
		seguindo: body.seguindo === true,
		me_segue: body.me_segue === true,
		colegas: body.colegas === true
	};
}

/** Rótulo do botão de seguir/deixar de seguir: assimétrico, sem aprovação. */
export function conexaoBotaoLabel(seguindo: boolean): string {
	return seguindo ? 'Deixar de seguir' : 'Seguir';
}


/** Nome exibido de um participante em Conexões: nome → e-mail. */
export function conexaoLabel(usuario: ConexaoUsuario): string {
	return usuario.nome?.trim() || usuario.email;
}

export type ConexaoSecaoKey = 'seguindo' | 'seguidores' | 'colegas';

export type ConexaoItem = {
	id: string;
	label: string;
	/** Já sigo esta pessoa (botão "Deixar de seguir"). */
	seguindo: boolean;
	/** Esta pessoa me segue (assimétrico: não há aprovação nem botão de aceitar). */
	meSegue: boolean;
	/** Colega de Projeto (conexão natural, derivada dos membros). */
	colega: boolean;
};

export type ConexaoSecao = {
	key: ConexaoSecaoKey;
	label: string;
	usuarios: ConexaoItem[];
};

export type ConexaoVinculo = {
	seguindo: boolean;
	meSegue: boolean;
	colega: boolean;
};

/** Vínculo entre o usuário atual e um Membro do Projeto (chave: userId no shell). */
export type VinculoMembro = ConexaoVinculo;

export const CONEXAO_SECOES_LABEL: Record<ConexaoSecaoKey, string> = {
	seguindo: 'Seguindo',
	seguidores: 'Seguidores',
	colegas: 'Colegas de Projeto'
};

function vinculoDoResumo(resumo: ConexoesResumo, usuarioId: string): ConexaoVinculo {
	const tem = (lista: ConexaoUsuario[]) => lista.some((usuario) => usuario.id === usuarioId);
	return {
		seguindo: tem(resumo.seguindo),
		meSegue: tem(resumo.seguidores),
		colega: tem(resumo.colegas)
	};
}

/** Estado do vínculo entre eu e um participante, a partir do resumo de Conexões. */
export function conexaoEstadoDoResumo(
	resumo: ConexoesResumo | null,
	usuarioId: string
): ConexaoVinculo {
	if (!resumo) return { seguindo: false, meSegue: false, colega: false };
	return vinculoDoResumo(resumo, usuarioId);
}

/**
 * Lista de Conexões do Currículo Vivo: seguindo, seguidores e colegas de
 * Projeto, cada um com o estado de seguir (sem aprovação, sem "aceitar").
 */
export function buildConexoesSeccoes(resumo: ConexoesResumo): ConexaoSecao[] {
	const secoes: { key: ConexaoSecaoKey; lista: ConexaoUsuario[] }[] = [
		{ key: 'seguindo', lista: resumo.seguindo },
		{ key: 'seguidores', lista: resumo.seguidores },
		{ key: 'colegas', lista: resumo.colegas }
	];
	return secoes.map(({ key, lista }) => ({
		key,
		label: CONEXAO_SECOES_LABEL[key],
		usuarios: lista.map((usuario) => ({
			id: usuario.id,
			label: conexaoLabel(usuario),
			...vinculoDoResumo(resumo, usuario.id)
		}))
	}));
}
