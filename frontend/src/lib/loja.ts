/**
 * Helpers puros da Loja de Cosméticos (`/loja`): filtros de categoria na URL,
 * parser do catálogo, composição do preview no próprio avatar/card e regras de
 * compra/equipamento. Todos os visuais vêm de `_cosmetics.css` (#192).
 */

import {
	cosmeticoCoverClass,
	cosmeticoEffectClass,
	cosmeticoFrameClass,
	cosmeticoTitleClass,
	isCategoriaCosmetico,
	isRaridade,
	type CategoriaCosmetico,
	type Raridade
} from '#lib/cosmeticos.ts';

export const LOJA_FILTROS = [
	{ key: 'todas', label: 'Todos' },
	{ key: 'moldura', label: 'Molduras' },
	{ key: 'capa', label: 'Capas' },
	{ key: 'efeito', label: 'Efeitos' },
	{ key: 'titulo', label: 'Títulos' }
] as const;

export type LojaCategoriaFiltro = (typeof LOJA_FILTROS)[number]['key'];

export type CosmeticoLojaItem = {
	id: string;
	slug: string;
	nome: string;
	descricao: string;
	categoria: CategoriaCosmetico;
	raridade: Raridade;
	precoCreditos: number;
	tokenKey: string;
	owned: boolean;
	equipped: boolean;
};

export type LojaCatalogo = {
	saldo: number;
	items: CosmeticoLojaItem[];
};

export type PreviaCosmeticos = Record<CategoriaCosmetico, CosmeticoLojaItem | null>;

export function parseLojaCategoriaFiltro(value: string | null | undefined): LojaCategoriaFiltro {
	if (value === 'moldura' || value === 'capa' || value === 'efeito' || value === 'titulo') {
		return value;
	}
	return 'todas';
}

export function lojaFiltroHref(key: LojaCategoriaFiltro): string {
	return key === 'todas' ? '/loja' : `/loja?categoria=${key}`;
}

export function parseCosmeticoItem(raw: unknown): CosmeticoLojaItem | null {
	if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null;
	const rec = raw as Record<string, unknown>;
	if (
		typeof rec.id !== 'string' ||
		typeof rec.slug !== 'string' ||
		typeof rec.nome !== 'string' ||
		!isCategoriaCosmetico(rec.categoria) ||
		!isRaridade(rec.raridade) ||
		typeof rec.token_key !== 'string' ||
		!rec.token_key.trim()
	) {
		return null;
	}
	const preco =
		typeof rec.preco_creditos === 'number' && Number.isFinite(rec.preco_creditos)
			? Math.max(0, Math.floor(rec.preco_creditos))
			: 0;
	return {
		id: rec.id,
		slug: rec.slug,
		nome: rec.nome,
		descricao: typeof rec.descricao === 'string' ? rec.descricao : '',
		categoria: rec.categoria,
		raridade: rec.raridade,
		precoCreditos: preco,
		tokenKey: rec.token_key.trim(),
		owned: Boolean(rec.owned),
		equipped: Boolean(rec.equipped)
	};
}

export function parseLojaCatalogo(payload: unknown): LojaCatalogo {
	if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
		return { saldo: 0, items: [] };
	}
	const rec = payload as Record<string, unknown>;
	const saldo =
		typeof rec.saldo === 'number' && Number.isFinite(rec.saldo)
			? Math.max(0, Math.floor(rec.saldo))
			: 0;
	const items = Array.isArray(rec.items)
		? rec.items
				.map(parseCosmeticoItem)
				.filter((item): item is CosmeticoLojaItem => item !== null)
		: [];
	return { saldo, items };
}

export function filtrarCosmeticosPorCategoria(
	items: CosmeticoLojaItem[],
	filtro: LojaCategoriaFiltro
): CosmeticoLojaItem[] {
	if (filtro === 'todas') return items;
	return items.filter((item) => item.categoria === filtro);
}

export function contarPorCategoria(
	items: CosmeticoLojaItem[]
): Record<LojaCategoriaFiltro, number> {
	const counts: Record<LojaCategoriaFiltro, number> = {
		todas: items.length,
		moldura: 0,
		capa: 0,
		efeito: 0,
		titulo: 0
	};
	for (const item of items) {
		counts[item.categoria] += 1;
	}
	return counts;
}

export function cosmeticoClassName(
	categoria: CategoriaCosmetico,
	tokenKey?: string | null
): string {
	switch (categoria) {
		case 'moldura':
			return cosmeticoFrameClass(tokenKey);
		case 'capa':
			return cosmeticoCoverClass(tokenKey);
		case 'efeito':
			return cosmeticoEffectClass(tokenKey);
		case 'titulo':
			return cosmeticoTitleClass(tokenKey);
	}
}

export function saldoSuficiente(item: Pick<CosmeticoLojaItem, 'precoCreditos'>, saldo: number): boolean {
	return saldo >= item.precoCreditos;
}

/**
 * Monta o conjunto de Cosméticos exibido no preview ao vivo: parte do que o
 * participante já tem equipado e aplica o item escolhido apenas na sua categoria.
 */
export function montarPreviaCosmeticos(
	items: CosmeticoLojaItem[],
	previewId: string | null | undefined
): PreviaCosmeticos {
	const previa: PreviaCosmeticos = {
		moldura: null,
		capa: null,
		efeito: null,
		titulo: null
	};
	for (const item of items) {
		if (item.equipped) {
			previa[item.categoria] = item;
		}
	}
	if (previewId) {
		const escolhido = items.find((item) => item.id === previewId);
		if (escolhido) {
			previa[escolhido.categoria] = escolhido;
		}
	}
	return previa;
}

export function formatPrecoCreditos(preco: number): string {
	const safe = Number.isFinite(preco) && preco > 0 ? Math.floor(preco) : 0;
	return safe === 1 ? '1 Crédito' : `${safe} Créditos`;
}
