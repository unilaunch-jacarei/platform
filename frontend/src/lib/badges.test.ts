import { expect, test } from 'bun:test';
import {
	badgeCriteriaLabel,
	countPinnedBadges,
	formatCreditReward,
	parseBadgeAba,
	parseBadgeCatalog,
	parseComunidadeAwards,
	parseCreditSaldo,
	parseCreditSaldoOrNull,
	parseUserBadges,
	raridadeLabel,
	raridadeTone
} from './badges.ts';

test('parseBadgeAba resolve valores válidos e usa catalogo como padrão', () => {
	expect(parseBadgeAba('minhas')).toBe('minhas');
	expect(parseBadgeAba('comunidade')).toBe('comunidade');
	expect(parseBadgeAba('catalogo')).toBe('catalogo');
	expect(parseBadgeAba('desconhecida')).toBe('catalogo');
	expect(parseBadgeAba(null)).toBe('catalogo');
});

test('helpers de raridade e recompensa retornam rótulos e tons semânticos', () => {
	expect(raridadeLabel('comum')).toBe('Comum');
	expect(raridadeLabel('rara')).toBe('Rara');
	expect(raridadeLabel('epica')).toBe('Épica');
	expect(raridadeLabel('lendaria')).toBe('Lendária');

	expect(raridadeTone('comum')).toBe('neutral');
	expect(raridadeTone('rara')).toBe('info');
	expect(raridadeTone('epica')).toBe('brand');
	expect(raridadeTone('lendaria')).toBe('warning');

	expect(formatCreditReward(350)).toBe('+350 Créditos');
	expect(formatCreditReward(-10)).toBe('+0 Créditos');
});

test('badgeCriteriaLabel descreve horas trabalhadas ou mérito', () => {
	expect(
		badgeCriteriaLabel({ grantType: 'merit', criteriaType: null, criteriaValue: null })
	).toBe('Reconhecimento por mérito');
	expect(
		badgeCriteriaLabel({ grantType: 'automatic', criteriaType: 'hours_worked', criteriaValue: 1 })
	).toBe('1 hora trabalhada');
	expect(
		badgeCriteriaLabel({ grantType: 'automatic', criteriaType: 'hours_worked', criteriaValue: 50 })
	).toBe('50 horas trabalhadas');
});

test('parsers normalizam catálogo, conquistas do usuário, comunidade e saldo', () => {
	const catalog = parseBadgeCatalog([
		{
			id: 'b-1',
			name: 'Maratonista',
			description: '50h no Ponto',
			icon: 'clock',
			grant_type: 'automatic',
			criteria_type: 'hours_worked',
			criteria_value: 50,
			raridade: 'rara',
			credit_reward: 150
		}
	]);
	expect(catalog).toHaveLength(1);
	expect(catalog[0]?.raridade).toBe('rara');
	expect(catalog[0]?.creditReward).toBe(150);

	const minhas = parseUserBadges([
		{
			id: 'ub-1',
			badge_id: 'b-1',
			user_id: 'u-1',
			awarded_at: '2026-12-20T12:00:00Z',
			is_pinned: true,
			badge: catalog[0]
		},
		{
			id: 'ub-2',
			badge_id: 'b-2',
			user_id: 'u-1',
			awarded_at: '2026-12-19T12:00:00Z',
			is_pinned: false
		}
	]);
	expect(countPinnedBadges(minhas)).toBe(1);

	const comunidade = parseComunidadeAwards([
		{
			id: 'ub-1',
			awarded_at: '2026-12-20T12:00:00Z',
			is_pinned: true,
			badge: {
				id: 'b-1',
				name: 'Maratonista',
				grant_type: 'automatic',
				raridade: 'epica',
				credit_reward: 350
			},
			user: {
				id: 'u-1',
				nome: 'Ana',
				papel_conta: 'desenvolvedor',
				email: 'nao-deve-vazar@example.com'
			}
		}
	]);
	expect(comunidade).toHaveLength(1);
	expect('email' in (comunidade[0]?.user ?? {})).toBe(false);
	expect(parseCreditSaldo({ saldo: 420 })).toBe(420);
	expect(parseCreditSaldo(null)).toBe(0);
});

test('parseCreditSaldoOrNull distingue saldo disponível de resposta indisponível', () => {
	expect(parseCreditSaldoOrNull({ saldo: 420 })).toBe(420);
	expect(parseCreditSaldoOrNull({ saldo: 0 })).toBe(0);
	expect(parseCreditSaldoOrNull({ saldo: -12.7 })).toBe(0);
	expect(parseCreditSaldoOrNull({ saldo: 33.9 })).toBe(33);
	expect(parseCreditSaldoOrNull(null)).toBeNull();
	expect(parseCreditSaldoOrNull({})).toBeNull();
	expect(parseCreditSaldoOrNull({ saldo: '420' })).toBeNull();
	expect(parseCreditSaldoOrNull({ saldo: Number.NaN })).toBeNull();
});
