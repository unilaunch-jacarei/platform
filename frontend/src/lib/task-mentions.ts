/** Autocomplete de **Menção**: acha o trecho digitado depois do `@` e o troca pelo nome. */

export type MentionOption = {
	id: string;
	name: string;
};

type MentionQuery = {
	start: number;
	query: string;
};

const MAX_QUERY_LENGTH = 60;

function isWordCharacter(value: string): boolean {
	return /[\p{L}\p{N}_]/u.test(value);
}

/** Trecho `@…` em edição imediatamente antes do cursor, ou null quando não há menção. */
export function mentionQuery(text: string, caret: number): MentionQuery | null {
	const position = Math.max(0, Math.min(caret, text.length));
	const start = text.lastIndexOf('@', position - 1);
	if (start < 0) return null;
	if (start > 0 && isWordCharacter(text[start - 1])) return null;

	const query = text.slice(start + 1, position);
	if (query.length > MAX_QUERY_LENGTH || query.includes('\n')) return null;
	return { start, query };
}

function normalize(value: string): string {
	return value
		.normalize('NFD')
		.replace(/[\u0300-\u036f]/g, '')
		.toLocaleLowerCase('pt-BR')
		.trim();
}

/** Membros do Quadro que casam com o que foi digitado, sem diferenciar caixa nem acento. */
export function filterMentionOptions(
	options: MentionOption[],
	query: string
): MentionOption[] {
	const needle = normalize(query);
	if (!needle) return options;
	return options.filter((option) => normalize(option.name).includes(needle));
}

/** Troca o trecho `@consulta` pelo nome escolhido e devolve o cursor depois da menção. */
export function applyMention(
	text: string,
	start: number,
	caret: number,
	name: string
): { text: string; caret: number } {
	const rest = text.slice(caret);
	const needsSpace = rest.length === 0 || !/^[\s,.;:!?)\]]/.test(rest);
	const inserted = needsSpace ? `@${name} ` : `@${name}`;
	return {
		text: `${text.slice(0, start)}${inserted}${rest}`,
		caret: start + inserted.length
	};
}
