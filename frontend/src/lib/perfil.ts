import { asRecord } from './json.ts';

export type PerfilCurso = {
	id: string;
	nome: string;
};

export type ImagemDePerfil = {
	versao: string;
};

export type Perfil = {
	id: string;
	nome: string;
	email: string;
	curso: PerfilCurso | null;
	semestre: number | null;
	bio: string | null;
	imagem: ImagemDePerfil | null;
};

export type PerfilFormValues = {
	nome: string;
	curso_id: string;
	curso_nome: string;
	semestre: string;
	bio: string;
};

export type PerfilErros = Partial<Record<'nome' | 'curso' | 'semestre' | 'bio', string>>;

export const MAX_NOME = 255;
export const MAX_BIO = 500;
export const MAX_IMAGEM_BYTES = 2 * 1024 * 1024;
export const TAMANHOS_IMAGEM = [64, 128, 512] as const;
export const FORMATOS_IMAGEM = ['image/jpeg', 'image/png', 'image/webp'] as const;

export type TamanhoImagem = (typeof TAMANHOS_IMAGEM)[number];

export type ArquivoDeImagem = {
	type: string;
	size: number;
};

export type RecorteQuadrado = {
	x: number;
	y: number;
	lado: number;
};

/** Enquadramento do recorte escolhido pela pessoa; 0 mantém o centro da foto. */
export type Enquadramento = {
	deslocamentoX: number;
	deslocamentoY: number;
	zoom: number;
};

export const ENQUADRAMENTO_PADRAO: Enquadramento = {
	deslocamentoX: 0,
	deslocamentoY: 0,
	zoom: 1
};

/** Versão da imagem de perfil exposta em qualquer identidade pública. */
export function parseImagemDePerfil(value: unknown): ImagemDePerfil | null {
	const imagem = asRecord(value);
	if (!imagem || typeof imagem.versao !== 'string' || !imagem.versao) {
		return null;
	}
	return { versao: imagem.versao };
}

/** URL da variante entregue pelo BFF; a versão escolhe a foto e invalida o cache longo. */
export function imagemDePerfilUrl(versao: string, tamanho: TamanhoImagem): string {
	return `/api/perfil/imagem/${tamanho}?v=${encodeURIComponent(versao)}`;
}

/** Variantes oferecidas por tamanho exibido: o cartão de 64 px nunca pede 512. */
const SRCSET_POR_TAMANHO: Record<TamanhoImagem, readonly TamanhoImagem[]> = {
	64: [64, 128],
	128: [128, 512],
	512: TAMANHOS_IMAGEM
};

/** Srcset com as variantes úteis ao tamanho de exibição, para o navegador escolher. */
export function imagemDePerfilSrcset(versao: string, tamanho: TamanhoImagem = 512): string {
	return SRCSET_POR_TAMANHO[tamanho]
		.map((variante) => `${imagemDePerfilUrl(versao, variante)} ${variante}w`)
		.join(', ');
}

export function validarImagemDePerfil(arquivo: ArquivoDeImagem | null): string | null {
	if (!arquivo) return 'Escolha uma imagem.';
	if (!arquivo.size) return 'O arquivo está vazio.';
	if (!(FORMATOS_IMAGEM as readonly string[]).includes(arquivo.type.toLowerCase())) {
		return 'Envie uma imagem JPEG, PNG ou WebP.';
	}
	if (arquivo.size > MAX_IMAGEM_BYTES) return 'A imagem deve ter no máximo 2 MB.';
	return null;
}

function limitar(valor: number, minimo: number, maximo: number): number {
	return Math.min(maximo, Math.max(minimo, valor));
}

function normalizarZoom(valor: number, ladoDisponivel: number): number {
	if (!Number.isFinite(valor) || valor < 1) return 1;
	return Math.min(valor, ladoDisponivel);
}

function normalizarDeslocamento(valor: number): number {
	return Number.isFinite(valor) ? limitar(valor, -1, 1) : 0;
}

/**
 * Região quadrada da imagem original, em pixels da fonte. Sem enquadramento,
 * recorta o centro; o zoom aproxima e o deslocamento move até a borda.
 */
export function recorteQuadrado(
	largura: number,
	altura: number,
	enquadramento: Enquadramento = ENQUADRAMENTO_PADRAO
): RecorteQuadrado {
	if (!(largura > 0) || !(altura > 0)) return { x: 0, y: 0, lado: 0 };

	const disponivel = Math.min(largura, altura);
	const lado = Math.floor(disponivel / normalizarZoom(enquadramento.zoom, disponivel));
	const folgaX = largura - lado;
	const folgaY = altura - lado;
	const deslocamentoX = normalizarDeslocamento(enquadramento.deslocamentoX);
	const deslocamentoY = normalizarDeslocamento(enquadramento.deslocamentoY);

	return {
		x: Math.floor(limitar(folgaX / 2 + (deslocamentoX * folgaX) / 2, 0, folgaX)),
		y: Math.floor(limitar(folgaY / 2 + (deslocamentoY * folgaY) / 2, 0, folgaY)),
		lado: Math.max(1, lado)
	};
}

/** Move o enquadramento pelo arraste na prévia, preservando o zoom escolhido. */
export function deslocarEnquadramento(
	enquadramento: Enquadramento,
	deltaX: number,
	deltaY: number,
	tamanhoDaJanela: number
): Enquadramento {
	const escala = tamanhoDaJanela > 0 ? 2 / tamanhoDaJanela : 0;
	return {
		zoom: enquadramento.zoom,
		deslocamentoX: normalizarDeslocamento(enquadramento.deslocamentoX + deltaX * escala),
		deslocamentoY: normalizarDeslocamento(enquadramento.deslocamentoY + deltaY * escala)
	};
}

function parseCurso(value: unknown): PerfilCurso | null {
	const curso = asRecord(value);
	if (!curso || typeof curso.id !== 'string' || typeof curso.nome !== 'string') {
		return null;
	}
	return { id: curso.id, nome: curso.nome };
}

function parseSemestre(value: unknown): number | null {
	return typeof value === 'number' && Number.isInteger(value) && value >= 1 && value <= 12
		? value
		: null;
}

export function parsePerfil(payload: unknown): Perfil | null {
	const perfil = asRecord(payload);
	if (!perfil || typeof perfil.id !== 'string' || typeof perfil.email !== 'string') {
		return null;
	}

	return {
		id: perfil.id,
		nome: typeof perfil.nome === 'string' ? perfil.nome : '',
		email: perfil.email,
		curso: parseCurso(perfil.curso),
		semestre: parseSemestre(perfil.semestre),
		bio: typeof perfil.bio === 'string' ? perfil.bio : null,
		imagem: parseImagemDePerfil(perfil.imagem)
	};
}

export function lerValoresPerfil(form: FormData): PerfilFormValues {
	const texto = (campo: string) => String(form.get(campo) ?? '').trim();
	return {
		nome: texto('nome'),
		curso_id: texto('curso_id'),
		curso_nome: texto('curso_nome_display') || texto('curso_nome'),
		semestre: texto('semestre'),
		bio: texto('bio')
	};
}

export function validarPerfil(values: PerfilFormValues): PerfilErros {
	const erros: PerfilErros = {};

	if (!values.nome) {
		erros.nome = 'Informe seu nome.';
	} else if (values.nome.length > MAX_NOME) {
		erros.nome = `O nome pode ter no máximo ${MAX_NOME} caracteres.`;
	}

	if (values.curso_nome && !values.curso_id) {
		erros.curso = 'Selecione um curso do catálogo aprovado.';
	}

	if (values.semestre && !/^(?:[1-9]|1[0-2])$/.test(values.semestre)) {
		erros.semestre = 'O semestre deve estar entre 1 e 12.';
	}

	if (values.bio.length > MAX_BIO) {
		erros.bio = `A bio pode ter no máximo ${MAX_BIO} caracteres.`;
	}

	return erros;
}

export function payloadPerfil(values: PerfilFormValues): {
	nome: string;
	curso_id: string | null;
	semestre: number | null;
	bio: string | null;
} {
	return {
		nome: values.nome.trim(),
		curso_id: values.curso_id || null,
		semestre: values.semestre ? Number(values.semestre) : null,
		bio: values.bio.trim() || null
	};
}
