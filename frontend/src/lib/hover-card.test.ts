import { expect, test } from 'bun:test';
import {
	clampHoverCardPosition,
	HOVER_CLOSE_DELAY_MS,
	HOVER_OPEN_DELAY_MS,
	hoverCardHref,
	parseHoverCard
} from './hover-card.ts';

const payload = {
	id: 'u1',
	nome: 'Ana',
	email: 'ana@example.com',
	papel_conta: 'gerente',
	presenca: { estado: 'focado', atividade: 'No Ponto', projeto_id: null, ativo: true },
	cosmeticos_equipados: {
		moldura: {
			id: 'c1',
			slug: 'dourado-lendario',
			nome: 'Dourado Lendário',
			raridade: 'lendaria',
			token_key: 'dourado-lendario',
			categoria: 'moldura'
		},
		capa: {
			id: 'c2',
			slug: 'grade-cyber',
			nome: 'Grade Cyber',
			raridade: 'epica',
			token_key: 'grade-cyber',
			categoria: 'capa'
		},
		efeito: null,
		titulo: {
			id: 'c3',
			slug: 'pioneiro',
			nome: 'Pioneiro',
			raridade: 'epica',
			token_key: 'pioneiro',
			categoria: 'titulo'
		}
	},
	badges_destaque: [
		{
			id: 'ub1',
			badge_id: 'b1',
			user_id: 'u1',
			awarded_at: '2026-12-20T12:00:00Z',
			is_pinned: true,
			user: { id: 'u1', nome: 'Ana', email: 'ana@example.com' },
			badge: {
				id: 'b1',
				name: 'Pioneira',
				description: 'Primeiro projeto',
				icon: 'sparkles',
				raridade: 'rara',
				credit_reward: 150,
				grant_type: 'merit'
			}
		},
		{
			id: 'ub2',
			badge_id: 'b2',
			user_id: 'u1',
			awarded_at: '2026-12-19T12:00:00Z',
			is_pinned: true,
			badge: {
				id: 'b2',
				name: 'Maratonista',
				raridade: 'epica',
				credit_reward: 350,
				grant_type: 'automatic'
			}
		},
		{
			id: 'ub3',
			badge_id: 'b3',
			user_id: 'u1',
			awarded_at: '2026-12-18T12:00:00Z',
			is_pinned: true,
			badge: { id: 'b3', name: 'Mentor', raridade: 'lendaria', grant_type: 'merit' }
		},
		{
			id: 'ub4',
			badge_id: 'b4',
			user_id: 'u1',
			awarded_at: '2026-12-17T12:00:00Z',
			is_pinned: true,
			badge: { id: 'b4', name: 'Extra', raridade: 'comum', grant_type: 'merit' }
		}
	],
	total_badges: 7,
	contadores: { seguindo: 4, seguidores: 9 },
	vinculo: { seguindo: true, me_segue: false, colegas: true }
};

test('constantes de interação usam ~250ms e fechamento curto', () => {
	expect(HOVER_OPEN_DELAY_MS).toBe(250);
	expect(HOVER_CLOSE_DELAY_MS).toBeGreaterThan(0);
});

test('hoverCardHref aponta para /pessoas/[id] com encoding seguro', () => {
	expect(hoverCardHref('u1')).toBe('/pessoas/u1');
	expect(hoverCardHref('a/b')).toBe('/pessoas/a%2Fb');
});

test('parseHoverCard normaliza payload leve, cosméticos e no máximo 3 badges fixadas', () => {
	const parsed = parseHoverCard(payload);
	expect(parsed).not.toBeNull();
	expect(parsed?.id).toBe('u1');
	expect(parsed?.nome).toBe('Ana');
	expect(parsed?.papelConta).toBe('gerente');
	expect(parsed?.presenca).toEqual({
		estado: 'focado',
		atividade: 'No Ponto',
		projetoId: null,
		ativo: true
	});
	expect(parsed?.cosmeticosEquipados.moldura?.tokenKey).toBe('dourado-lendario');
	expect(parsed?.cosmeticosEquipados.capa?.tokenKey).toBe('grade-cyber');
	expect(parsed?.cosmeticosEquipados.efeito).toBeUndefined();
	expect(parsed?.cosmeticosEquipados.titulo?.nome).toBe('Pioneiro');
	expect(parsed?.badgesDestaque).toHaveLength(3);
	expect(parsed?.badgesDestaque.map((badge) => badge.name)).toEqual([
		'Pioneira',
		'Maratonista',
		'Mentor'
	]);
	expect(parsed?.badgesDestaque[0].raridade).toBe('rara');
	expect(parsed?.totalBadges).toBe(7);
	expect(parsed?.contadores).toEqual({ seguindo: 4, seguidores: 9 });
	expect(parsed?.vinculo).toEqual({ seguindo: true, meSegue: false, colegas: true });
	// O parser descarta qualquer campo não previsto, como e-mail.
	expect(JSON.stringify(parsed)).not.toContain('ana@example.com');
});

test('parseHoverCard trata payloads inválidos e campos ausentes com defaults seguros', () => {
	expect(parseHoverCard(null)).toBeNull();
	expect(parseHoverCard({})).toBeNull();
	expect(parseHoverCard({ id: '' })).toBeNull();
	expect(parseHoverCard({ id: 'u2' })).toEqual({
		id: 'u2',
		nome: '',
		papelConta: 'desenvolvedor',
		presenca: { estado: 'offline', atividade: null, projetoId: null, ativo: false },
		cosmeticosEquipados: {},
		badgesDestaque: [],
		totalBadges: 0,
		contadores: { seguindo: 0, seguidores: 0 },
		vinculo: { seguindo: false, meSegue: false, colegas: false }
	});
});

test('clampHoverCardPosition posiciona abaixo por padrão', () => {
	const position = clampHoverCardPosition({
		trigger: { top: 100, left: 300, width: 120, height: 32 },
		card: { width: 320, height: 260 },
		viewport: { width: 1280, height: 800 }
	});
	expect(position.placement).toBe('bottom');
	expect(position.top).toBe(142);
	expect(position.left).toBe(200);
});

test('clampHoverCardPosition inverte para cima perto do rodapé', () => {
	const position = clampHoverCardPosition({
		trigger: { top: 700, left: 300, width: 120, height: 32 },
		card: { width: 320, height: 260 },
		viewport: { width: 1280, height: 800 }
	});
	expect(position.placement).toBe('top');
	expect(position.top).toBe(700 - 260 - 10);
});

test('clampHoverCardPosition limita ao viewport nas bordas horizontais e verticais', () => {
	const leftEdge = clampHoverCardPosition({
		trigger: { top: 100, left: 0, width: 80, height: 32 },
		card: { width: 320, height: 260 },
		viewport: { width: 800, height: 600 }
	});
	expect(leftEdge.left).toBe(12);

	const rightEdge = clampHoverCardPosition({
		trigger: { top: 100, left: 720, width: 80, height: 32 },
		card: { width: 320, height: 260 },
		viewport: { width: 800, height: 600 }
	});
	expect(rightEdge.left).toBe(800 - 320 - 12);

	const tinyViewport = clampHoverCardPosition({
		trigger: { top: 10, left: 10, width: 40, height: 20 },
		card: { width: 400, height: 400 },
		viewport: { width: 300, height: 300 }
	});
	expect(tinyViewport.top).toBe(12);
	expect(tinyViewport.left).toBe(12);
});
