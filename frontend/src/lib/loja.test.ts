import { expect, test } from 'bun:test';
import {
	contarPorCategoria,
	cosmeticoClassName,
	filtrarCosmeticosPorCategoria,
	formatPrecoCreditos,
	lojaFiltroHref,
	montarPreviaCosmeticos,
	parseLojaCatalogo,
	parseLojaCategoriaFiltro,
	saldoSuficiente,
	type CosmeticoLojaItem
} from './loja.ts';

function item(overrides: Partial<CosmeticoLojaItem> = {}): CosmeticoLojaItem {
	return {
		id: '11111111-1111-1111-1111-111111111111',
		slug: 'neon-violeta',
		nome: 'Neon Violeta',
		descricao: 'Contorno violeta',
		categoria: 'moldura',
		raridade: 'comum',
		precoCreditos: 50,
		tokenKey: 'neon-violeta',
		owned: false,
		equipped: false,
		...overrides
	};
}

test('parseLojaCategoriaFiltro aceita categorias válidas e cai em todas', () => {
	expect(parseLojaCategoriaFiltro('moldura')).toBe('moldura');
	expect(parseLojaCategoriaFiltro('capa')).toBe('capa');
	expect(parseLojaCategoriaFiltro('efeito')).toBe('efeito');
	expect(parseLojaCategoriaFiltro('titulo')).toBe('titulo');
	expect(parseLojaCategoriaFiltro('todas')).toBe('todas');
	expect(parseLojaCategoriaFiltro('invalida')).toBe('todas');
	expect(parseLojaCategoriaFiltro(null)).toBe('todas');
});

test('lojaFiltroHref preserva a aba na URL', () => {
	expect(lojaFiltroHref('todas')).toBe('/loja');
	expect(lojaFiltroHref('moldura')).toBe('/loja?categoria=moldura');
});

test('parseLojaCatalogo normaliza catálogo e ignora itens inválidos', () => {
	const parsed = parseLojaCatalogo({
		saldo: 420.8,
		items: [
			{
				id: 'id-1',
				slug: 'neon-violeta',
				nome: 'Neon Violeta',
				descricao: 'Contorno',
				categoria: 'moldura',
				raridade: 'rara',
				preco_creditos: 150,
				token_key: 'neon-violeta',
				owned: true,
				equipped: false
			},
			{ id: 'id-2', categoria: 'avatar' },
			'quebrado'
		]
	});
	expect(parsed.saldo).toBe(420);
	expect(parsed.items).toHaveLength(1);
	expect(parsed.items[0]?.raridade).toBe('rara');
	expect(parsed.items[0]?.precoCreditos).toBe(150);
	expect(parsed.items[0]?.owned).toBe(true);
	expect(parsed.items[0]?.equipped).toBe(false);

	expect(parseLojaCatalogo(null)).toEqual({ saldo: 0, items: [] });
	expect(parseLojaCatalogo({ saldo: -5 })).toEqual({ saldo: 0, items: [] });
});

test('filtro e contagem por categoria classificam o catálogo', () => {
	const items = [
		item({ id: 'a', categoria: 'moldura' }),
		item({ id: 'b', categoria: 'capa', tokenKey: 'nebulosa-violeta' }),
		item({ id: 'c', categoria: 'titulo', tokenKey: 'construtor' }),
		item({ id: 'd', categoria: 'moldura' })
	];
	expect(filtrarCosmeticosPorCategoria(items, 'todas')).toHaveLength(4);
	expect(filtrarCosmeticosPorCategoria(items, 'moldura')).toHaveLength(2);
	expect(filtrarCosmeticosPorCategoria(items, 'efeito')).toHaveLength(0);
	expect(contarPorCategoria(items)).toEqual({
		todas: 4,
		moldura: 2,
		capa: 1,
		efeito: 0,
		titulo: 1
	});
});

test('cosmeticoClassName produz a classe semântica da categoria', () => {
	expect(cosmeticoClassName('moldura', 'neon-violeta')).toBe('cosmetic-frame-neon-violeta');
	expect(cosmeticoClassName('capa', 'grade-cyber')).toBe('cosmetic-cover-grade-cyber');
	expect(cosmeticoClassName('efeito', 'halo-lendario')).toBe('cosmetic-effect-halo-lendario');
	expect(cosmeticoClassName('titulo', 'mentor')).toBe('cosmetic-title-mentor');
	expect(cosmeticoClassName('moldura', 'inexistente')).toBe('');
	expect(cosmeticoClassName('moldura', null)).toBe('');
});

test('montarPreviaCosmeticos combina equipados com o item escolhido na sua categoria', () => {
	const items = [
		item({ id: 'eq-frame', categoria: 'moldura', owned: true, equipped: true }),
		item({ id: 'preview-cover', categoria: 'capa', tokenKey: 'horizonte-azul' }),
		item({ id: 'preview-frame', categoria: 'moldura', tokenKey: 'aurora-dupla' })
	];

	const base = montarPreviaCosmeticos(items, null);
	expect(base.moldura?.id).toBe('eq-frame');
	expect(base.capa).toBeNull();

	const comPreview = montarPreviaCosmeticos(items, 'preview-frame');
	expect(comPreview.moldura?.id).toBe('preview-frame');
	expect(comPreview.capa).toBeNull();

	const comCapa = montarPreviaCosmeticos(items, 'preview-cover');
	expect(comCapa.moldura?.id).toBe('eq-frame');
	expect(comCapa.capa?.id).toBe('preview-cover');

	const inexistente = montarPreviaCosmeticos(items, 'nao-existe');
	expect(inexistente.moldura?.id).toBe('eq-frame');
});

test('saldoSuficiente e formatPrecoCreditos respeitam o preço do item', () => {
	expect(saldoSuficiente({ precoCreditos: 150 }, 150)).toBe(true);
	expect(saldoSuficiente({ precoCreditos: 150 }, 149)).toBe(false);
	expect(formatPrecoCreditos(50)).toBe('50 Créditos');
	expect(formatPrecoCreditos(0)).toBe('0 Créditos');
	expect(formatPrecoCreditos(-10)).toBe('0 Créditos');
});
