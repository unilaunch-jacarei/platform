/**
 * Conexões (Conexão): vínculo social assimétrico (estilo Bluesky).
 *
 * Qualquer membro segue outro sem aprovação; colegas de Projeto são conexões
 * naturais, derivadas da lista de membros dos Projetos que participo. Não há
 * pedido de aprovação nem "aceitar".
 */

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
