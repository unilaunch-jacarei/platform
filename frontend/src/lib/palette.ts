/**
 * Helpers determinísticos de cor e iniciais para avatares de pessoas e
 * squircles de Projetos, apontando exclusivamente para tokens CSS de
 * `_themes.css` (nenhuma cor literal em componentes `.svelte`).
 */

export const PALETTE_TONE_COUNT = 8;

export type PaletteTone = {
	/** Índice 1..PALETTE_TONE_COUNT. */
	index: number;
	/** Valor CSS `var(--...-bg)`. */
	bgVar: string;
	/** Valor CSS `var(--...-fg)`. */
	fgVar: string;
};

/** Hash FNV-1a de 32 bits estável entre SSR e cliente. */
export function hashString(value: string): number {
	const normalized = value.trim().toLowerCase();
	let hash = 2166136261;
	for (let i = 0; i < normalized.length; i++) {
		hash ^= normalized.charCodeAt(i);
		hash = Math.imul(hash, 16777619);
	}
	return hash >>> 0;
}

function toneIndex(seed: string): number {
	return (hashString(seed) % PALETTE_TONE_COUNT) + 1;
}

/** Retorna o par de tokens determinístico para o avatar de uma pessoa. */
export function avatarTone(name: string): PaletteTone {
	const index = toneIndex(name);
	return {
		index,
		bgVar: `var(--avatar-${index}-bg)`,
		fgVar: `var(--avatar-${index}-fg)`
	};
}

/** Retorna o par de tokens determinístico para o ícone squircle de um Projeto. */
export function projectTone(seed: string): PaletteTone {
	const index = toneIndex(seed);
	return {
		index,
		bgVar: `var(--project-tone-${index}-bg)`,
		fgVar: `var(--project-tone-${index}-fg)`
	};
}

/** Extrai até 2 iniciais de um nome ou título de Projeto. */
export function initials(value: string): string {
	const parts = value.trim().split(/\s+/).filter(Boolean);
	if (parts.length === 0) return '?';
	if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
	return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}
