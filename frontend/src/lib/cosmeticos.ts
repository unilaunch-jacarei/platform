/**
 * Cosméticos e raridade de Badges/Loja (ADR 0004).
 *
 * Todos os visuais vivem em CSS/tokens (`_themes.css` + `_cosmetics.css`),
 * sem hex literal em componentes `.svelte`.
 */

import type { ChipTone } from '#lib/components/social/Chip/Chip.svelte';

export const RARIDADES = ['comum', 'rara', 'epica', 'lendaria'] as const;
export type Raridade = (typeof RARIDADES)[number];

export const CATEGORIAS_COSMETICO = ['moldura', 'capa', 'efeito', 'titulo'] as const;
export type CategoriaCosmetico = (typeof CATEGORIAS_COSMETICO)[number];

export const COSMETICO_FRAME_KEYS = [
	'neon-violeta',
	'aurora-dupla',
	'cristal-ciano',
	'dourado-lendario'
] as const;
export type CosmeticoFrameKey = (typeof COSMETICO_FRAME_KEYS)[number];

export const COSMETICO_COVER_KEYS = [
	'nebulosa-violeta',
	'grade-cyber',
	'horizonte-azul',
	'constelacao-dourada'
] as const;
export type CosmeticoCoverKey = (typeof COSMETICO_COVER_KEYS)[number];

export const COSMETICO_EFFECT_KEYS = [
	'borda-prismatica',
	'brilho-sutil',
	'vidro-estelar',
	'halo-lendario'
] as const;
export type CosmeticoEffectKey = (typeof COSMETICO_EFFECT_KEYS)[number];

export const COSMETICO_TITLE_KEYS = ['construtor', 'noturno', 'pioneiro', 'mentor'] as const;
export type CosmeticoTitleKey = (typeof COSMETICO_TITLE_KEYS)[number];

export type CosmeticoEquipado = {
	id: string;
	key: string;
	tokenKey: string;
	nome: string;
	categoria: CategoriaCosmetico;
	raridade: Raridade;
};

export type CosmeticosEquipados = {
	moldura?: CosmeticoEquipado;
	capa?: CosmeticoEquipado;
	efeito?: CosmeticoEquipado;
	titulo?: CosmeticoEquipado;
};

const RARIDADE_LABEL: Record<Raridade, string> = {
	comum: 'Comum',
	rara: 'Rara',
	epica: 'Épica',
	lendaria: 'Lendária'
};

const RARIDADE_TONE: Record<Raridade, ChipTone> = {
	comum: 'neutral',
	rara: 'info',
	epica: 'brand',
	lendaria: 'warning'
};

const CATEGORIA_LABEL: Record<CategoriaCosmetico, string> = {
	moldura: 'Moldura',
	capa: 'Capa',
	efeito: 'Efeito',
	titulo: 'Título'
};

const FRAME_KEY_SET: ReadonlySet<string> = new Set(COSMETICO_FRAME_KEYS);
const COVER_KEY_SET: ReadonlySet<string> = new Set(COSMETICO_COVER_KEYS);
const EFFECT_KEY_SET: ReadonlySet<string> = new Set(COSMETICO_EFFECT_KEYS);
const TITLE_KEY_SET: ReadonlySet<string> = new Set(COSMETICO_TITLE_KEYS);

export function isRaridade(value: unknown): value is Raridade {
	return typeof value === 'string' && (RARIDADES as readonly string[]).includes(value);
}

export function isCategoriaCosmetico(value: unknown): value is CategoriaCosmetico {
	return typeof value === 'string' && (CATEGORIAS_COSMETICO as readonly string[]).includes(value);
}

export function raridadeLabel(r: Raridade): string {
	return RARIDADE_LABEL[r];
}

export function raridadeTone(r: Raridade): ChipTone {
	return RARIDADE_TONE[r];
}

export function categoriaLabel(c: CategoriaCosmetico): string {
	return CATEGORIA_LABEL[c];
}

function resolveCosmeticClass(
	tokenKey: string | null | undefined,
	prefix: string,
	allowed: ReadonlySet<string>
): string {
	if (!tokenKey) return '';
	const normalized = tokenKey.trim().replace(new RegExp(`^${prefix}`), '');
	return allowed.has(normalized) ? `${prefix}${normalized}` : '';
}

export function cosmeticoFrameClass(tokenKey?: string | null): string {
	return resolveCosmeticClass(tokenKey, 'cosmetic-frame-', FRAME_KEY_SET);
}

export function cosmeticoCoverClass(tokenKey?: string | null): string {
	return resolveCosmeticClass(tokenKey, 'cosmetic-cover-', COVER_KEY_SET);
}

export function cosmeticoEffectClass(tokenKey?: string | null): string {
	return resolveCosmeticClass(tokenKey, 'cosmetic-effect-', EFFECT_KEY_SET);
}

export function cosmeticoTitleClass(tokenKey?: string | null): string {
	return resolveCosmeticClass(tokenKey, 'cosmetic-title-', TITLE_KEY_SET);
}

function parseCosmeticoEquipado(
	raw: unknown,
	expectedCategoria: CategoriaCosmetico
): CosmeticoEquipado | undefined {
	if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return undefined;
	const item = raw as Record<string, unknown>;
	const rawTokenKey =
		typeof item.tokenKey === 'string'
			? item.tokenKey
			: typeof item.token_key === 'string'
				? item.token_key
				: typeof item.cssToken === 'string'
					? item.cssToken
					: typeof item.css_token === 'string'
						? item.css_token
						: '';
	const tokenKey = rawTokenKey.trim();
	const id = typeof item.id === 'string' ? item.id.trim() : '';
	const nome = typeof item.nome === 'string' ? item.nome.trim() : '';
	const key = typeof item.key === 'string' && item.key.trim() ? item.key.trim() : tokenKey;
	const categoria = isCategoriaCosmetico(item.categoria) ? item.categoria : expectedCategoria;
	const raridade: Raridade = isRaridade(item.raridade) ? item.raridade : 'comum';

	if (!id || !tokenKey || !nome || categoria !== expectedCategoria) return undefined;

	return { id, key, tokenKey, nome, categoria, raridade };
}

export function parseCosmeticosEquipados(raw: unknown): CosmeticosEquipados {
	if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
	const record = raw as Record<string, unknown>;
	const result: CosmeticosEquipados = {};

	for (const categoria of CATEGORIAS_COSMETICO) {
		const parsed = parseCosmeticoEquipado(record[categoria], categoria);
		if (parsed) result[categoria] = parsed;
	}

	return result;
}
