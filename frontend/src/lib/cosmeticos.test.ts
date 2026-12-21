import { expect, test } from 'bun:test';
import {
	CATEGORIAS_COSMETICO,
	COSMETICO_COVER_KEYS,
	COSMETICO_EFFECT_KEYS,
	COSMETICO_FRAME_KEYS,
	COSMETICO_TITLE_KEYS,
	RARIDADES,
	categoriaLabel,
	cosmeticoCoverClass,
	cosmeticoEffectClass,
	cosmeticoFrameClass,
	cosmeticoTitleClass,
	isCategoriaCosmetico,
	isRaridade,
	parseCosmeticosEquipados,
	raridadeLabel,
	raridadeTone
} from './cosmeticos';

test('listas canônicas cobrem 4 raridades, 4 categorias e 16 cosméticos', () => {
	expect(RARIDADES).toEqual(['comum', 'rara', 'epica', 'lendaria']);
	expect(CATEGORIAS_COSMETICO).toEqual(['moldura', 'capa', 'efeito', 'titulo']);
	expect(COSMETICO_FRAME_KEYS).toEqual([
		'neon-violeta',
		'aurora-dupla',
		'cristal-ciano',
		'dourado-lendario'
	]);
	expect(COSMETICO_COVER_KEYS).toEqual([
		'nebulosa-violeta',
		'grade-cyber',
		'horizonte-azul',
		'constelacao-dourada'
	]);
	expect(COSMETICO_EFFECT_KEYS).toEqual([
		'borda-prismatica',
		'brilho-sutil',
		'vidro-estelar',
		'halo-lendario'
	]);
	expect(COSMETICO_TITLE_KEYS).toEqual(['construtor', 'noturno', 'pioneiro', 'mentor']);
});

test('type guards validam raridade e categoria corretamente', () => {
	expect(isRaridade('comum')).toBe(true);
	expect(isRaridade('lendaria')).toBe(true);
	expect(isRaridade('mitica')).toBe(false);
	expect(isRaridade(null)).toBe(false);

	expect(isCategoriaCosmetico('moldura')).toBe(true);
	expect(isCategoriaCosmetico('titulo')).toBe(true);
	expect(isCategoriaCosmetico('avatar')).toBe(false);
	expect(isCategoriaCosmetico(undefined)).toBe(false);
});

test('raridadeLabel e raridadeTone retornam rótulos em PT-BR e tons de Chip', () => {
	expect(raridadeLabel('comum')).toBe('Comum');
	expect(raridadeLabel('rara')).toBe('Rara');
	expect(raridadeLabel('epica')).toBe('Épica');
	expect(raridadeLabel('lendaria')).toBe('Lendária');

	expect(raridadeTone('comum')).toBe('neutral');
	expect(raridadeTone('rara')).toBe('info');
	expect(raridadeTone('epica')).toBe('brand');
	expect(raridadeTone('lendaria')).toBe('warning');
});

test('categoriaLabel retorna rótulos em PT-BR', () => {
	expect(categoriaLabel('moldura')).toBe('Moldura');
	expect(categoriaLabel('capa')).toBe('Capa');
	expect(categoriaLabel('efeito')).toBe('Efeito');
	expect(categoriaLabel('titulo')).toBe('Título');
});

test('helpers de classe retornam cosmetic-<categoria>-<key> apenas para chaves conhecidas', () => {
	expect(cosmeticoFrameClass('neon-violeta')).toBe('cosmetic-frame-neon-violeta');
	expect(cosmeticoFrameClass('aurora-dupla')).toBe('cosmetic-frame-aurora-dupla');
	expect(cosmeticoFrameClass('cristal-ciano')).toBe('cosmetic-frame-cristal-ciano');
	expect(cosmeticoFrameClass('dourado-lendario')).toBe('cosmetic-frame-dourado-lendario');
	expect(cosmeticoFrameClass('inexistente')).toBe('');
	expect(cosmeticoFrameClass(null)).toBe('');

	expect(cosmeticoCoverClass('nebulosa-violeta')).toBe('cosmetic-cover-nebulosa-violeta');
	expect(cosmeticoCoverClass('grade-cyber')).toBe('cosmetic-cover-grade-cyber');
	expect(cosmeticoCoverClass('horizonte-azul')).toBe('cosmetic-cover-horizonte-azul');
	expect(cosmeticoCoverClass('constelacao-dourada')).toBe('cosmetic-cover-constelacao-dourada');
	expect(cosmeticoCoverClass('')).toBe('');

	expect(cosmeticoEffectClass('borda-prismatica')).toBe('cosmetic-effect-borda-prismatica');
	expect(cosmeticoEffectClass('brilho-sutil')).toBe('cosmetic-effect-brilho-sutil');
	expect(cosmeticoEffectClass('vidro-estelar')).toBe('cosmetic-effect-vidro-estelar');
	expect(cosmeticoEffectClass('halo-lendario')).toBe('cosmetic-effect-halo-lendario');
	expect(cosmeticoEffectClass('desconhecido')).toBe('');

	expect(cosmeticoTitleClass('construtor')).toBe('cosmetic-title-construtor');
	expect(cosmeticoTitleClass('noturno')).toBe('cosmetic-title-noturno');
	expect(cosmeticoTitleClass('pioneiro')).toBe('cosmetic-title-pioneiro');
	expect(cosmeticoTitleClass('mentor')).toBe('cosmetic-title-mentor');
	expect(cosmeticoTitleClass(undefined)).toBe('');
});

test('helpers de classe também aceitam o nome completo com prefixo cosmetic-*', () => {
	expect(cosmeticoFrameClass('cosmetic-frame-neon-violeta')).toBe('cosmetic-frame-neon-violeta');
	expect(cosmeticoCoverClass('cosmetic-cover-grade-cyber')).toBe('cosmetic-cover-grade-cyber');
	expect(cosmeticoEffectClass('cosmetic-effect-halo-lendario')).toBe('cosmetic-effect-halo-lendario');
	expect(cosmeticoTitleClass('cosmetic-title-mentor')).toBe('cosmetic-title-mentor');
});

test('parseCosmeticosEquipados normaliza payload válido e ignora campos inválidos', () => {
	const raw = {
		moldura: {
			id: 'c1',
			key: 'moldura-neon-violeta',
			tokenKey: 'neon-violeta',
			nome: 'Neon Violeta',
			categoria: 'moldura',
			raridade: 'rara'
		},
		capa: {
			id: 'c2',
			key: 'capa-constelacao-dourada',
			token_key: 'constelacao-dourada',
			nome: 'Constelação Dourada',
			categoria: 'capa',
			raridade: 'lendaria'
		},
		efeito: {
			id: 'c3',
			nome: 'Inválido sem token',
			categoria: 'efeito',
			raridade: 'comum'
		},
		titulo: {
			id: 'c4',
			key: 'titulo-mentor',
			tokenKey: 'mentor',
			nome: 'Mentor',
			categoria: 'titulo',
			raridade: 'epica'
		}
	};

	const parsed = parseCosmeticosEquipados(raw);
	expect(parsed.moldura?.tokenKey).toBe('neon-violeta');
	expect(parsed.moldura?.raridade).toBe('rara');
	expect(parsed.capa?.tokenKey).toBe('constelacao-dourada');
	expect(parsed.capa?.raridade).toBe('lendaria');
	expect(parsed.efeito).toBeUndefined();
	expect(parsed.titulo?.tokenKey).toBe('mentor');
	expect(parsed.titulo?.nome).toBe('Mentor');
});

test('parseCosmeticosEquipados aceita null, undefined e valores não-objeto', () => {
	expect(parseCosmeticosEquipados(null)).toEqual({});
	expect(parseCosmeticosEquipados(undefined)).toEqual({});
	expect(parseCosmeticosEquipados('invalido')).toEqual({});
	expect(parseCosmeticosEquipados([])).toEqual({});
});
