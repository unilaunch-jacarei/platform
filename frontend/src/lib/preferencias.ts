export type Tema = 'light' | 'dark' | 'system';

export type Preferencias = {
	tema: Tema;
	notificar_interacoes: boolean;
	notificar_badges: boolean;
	notificar_tarefas: boolean;
};

export const TEMA_PADRAO: Tema = 'dark';

const TEMAS: readonly Tema[] = ['light', 'dark', 'system'];

type BackendRecord = Record<string, unknown>;

export function normalizarTema(valor: unknown): Tema {
	return TEMAS.includes(valor as Tema) ? (valor as Tema) : TEMA_PADRAO;
}

export function preferenciasPadrao(): Preferencias {
	return {
		tema: TEMA_PADRAO,
		notificar_interacoes: true,
		notificar_badges: true,
		notificar_tarefas: true
	};
}

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' && !Array.isArray(value)
		? (value as BackendRecord)
		: null;
}

function avisoLigado(valor: unknown): boolean {
	return typeof valor === 'boolean' ? valor : true;
}

export function parsePreferencias(payload: unknown): Preferencias | null {
	const registro = asRecord(payload);
	if (!registro) return null;

	return {
		tema: normalizarTema(registro.tema),
		notificar_interacoes: avisoLigado(registro.notificar_interacoes),
		notificar_badges: avisoLigado(registro.notificar_badges),
		notificar_tarefas: avisoLigado(registro.notificar_tarefas)
	};
}

export function temaDoDocumento(payload: unknown): Tema {
	return parsePreferencias(payload)?.tema ?? TEMA_PADRAO;
}

function preferenciaLigada(valor: FormDataEntryValue | null): boolean {
	return valor === 'on' || valor === 'true' || valor === '1';
}

export function preferenciasDoFormulario(form: FormData): Preferencias {
	return {
		tema: normalizarTema(form.get('tema')),
		notificar_interacoes: preferenciaLigada(form.get('notificar_interacoes')),
		notificar_badges: preferenciaLigada(form.get('notificar_badges')),
		notificar_tarefas: preferenciaLigada(form.get('notificar_tarefas'))
	};
}

export const SENHA_MINIMA = 8;

export type SenhaFormValues = {
	senha_atual: string;
	senha_nova: string;
};

export type SenhaErros = Partial<Record<keyof SenhaFormValues, string>>;

export function lerValoresSenha(form: FormData): SenhaFormValues {
	return {
		senha_atual: String(form.get('senha_atual') ?? ''),
		senha_nova: String(form.get('senha_nova') ?? '')
	};
}

export function validarSenha(values: SenhaFormValues): SenhaErros {
	const erros: SenhaErros = {};
	if (values.senha_atual === '') {
		erros.senha_atual = 'Informe sua senha atual.';
	}
	if (values.senha_nova.length < SENHA_MINIMA) {
		erros.senha_nova = `A nova senha precisa ter pelo menos ${SENHA_MINIMA} caracteres.`;
	} else if (values.senha_nova === values.senha_atual) {
		erros.senha_nova = 'A nova senha precisa ser diferente da atual.';
	}
	return erros;
}
