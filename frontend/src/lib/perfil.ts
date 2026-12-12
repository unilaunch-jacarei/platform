export type PerfilCurso = {
	id: string;
	nome: string;
};

export type Perfil = {
	id: string;
	nome: string;
	email: string;
	curso: PerfilCurso | null;
	semestre: number | null;
	bio: string | null;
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

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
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
		bio: typeof perfil.bio === 'string' ? perfil.bio : null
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
