/**
 * Papel de conta (Papel de conta): Desenvolvedor, Cliente ou Gerente.
 *
 * O papel de conta governa o que a pessoa faz na plataforma como um todo e é
 * independente do papel por Projeto (owner/admin/member/viewer). Um Gerente
 * pode atuar como member em outro Projeto.
 */

export const PAPEIS_CONTA = ['desenvolvedor', 'cliente', 'gerente'] as const;

export type PapelConta = (typeof PAPEIS_CONTA)[number];

export const PAPEL_CONTA_PADRAO: PapelConta = 'desenvolvedor';

const PAPEL_CONTA_LABEL: Record<PapelConta, string> = {
	desenvolvedor: 'Desenvolvedor',
	cliente: 'Cliente',
	gerente: 'Gerente'
};

const PAPEL_CONTA_DESCRICAO: Record<PapelConta, string> = {
	desenvolvedor: 'Executa Tarefas, registra Ponto e constrói seu Currículo Vivo.',
	cliente: 'Acompanha o progresso dos Projetos dos quais participa.',
	gerente: 'Lança Projetos, estrutura o time e acompanha métricas.'
};

export function isPapelConta(value: unknown): value is PapelConta {
	return typeof value === 'string' && (PAPEIS_CONTA as readonly string[]).includes(value);
}

/** Normaliza um valor vindo do backend; desconhecido cai no papel padrão. */
export function parsePapelConta(value: unknown): PapelConta {
	return isPapelConta(value) ? value : PAPEL_CONTA_PADRAO;
}

export function papelContaLabel(papel: PapelConta): string {
	return PAPEL_CONTA_LABEL[papel];
}

export function papelContaDescricao(papel: PapelConta): string {
	return PAPEL_CONTA_DESCRICAO[papel];
}
