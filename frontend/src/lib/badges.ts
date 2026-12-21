import type { ChipTone } from '#lib/components/social/Chip/Chip.svelte';
import { parsePapelConta, type PapelConta } from './papel-conta.ts';

export type BadgeRaridade = 'comum' | 'rara' | 'epica' | 'lendaria';
export type BadgeGrantType = 'automatic' | 'merit';
export type BadgeAba = 'catalogo' | 'minhas' | 'comunidade';

export const MAX_PINNED_BADGES = 3;

export const BADGE_ABAS: { key: BadgeAba; label: string }[] = [
	{ key: 'catalogo', label: 'Catálogo' },
	{ key: 'minhas', label: 'Minhas' },
	{ key: 'comunidade', label: 'Comunidade' }
];

export type BadgeItem = {
	id: string;
	name: string;
	description: string | null;
	icon: string | null;
	imageUrl: string | null;
	grantType: BadgeGrantType;
	criteriaType: string | null;
	criteriaValue: number | null;
	raridade: BadgeRaridade;
	creditReward: number;
};

export type UserBadgeItem = {
	id: string;
	badgeId: string;
	userId: string;
	awardedAt: string;
	justification: string | null;
	isPinned: boolean;
	badge: BadgeItem | null;
};

export type ComunidadeBadgeAward = {
	id: string;
	badge: BadgeItem;
	user: {
		id: string;
		nome: string;
		papelConta: PapelConta;
	};
	awardedAt: string;
	isPinned: boolean;
};

export function parseBadgeAba(value: string | null | undefined): BadgeAba {
	if (value === 'minhas' || value === 'comunidade' || value === 'catalogo') {
		return value;
	}
	return 'catalogo';
}

export function isBadgeRaridade(value: unknown): value is BadgeRaridade {
	return value === 'comum' || value === 'rara' || value === 'epica' || value === 'lendaria';
}

export function raridadeLabel(raridade: BadgeRaridade): string {
	switch (raridade) {
		case 'rara':
			return 'Rara';
		case 'epica':
			return 'Épica';
		case 'lendaria':
			return 'Lendária';
		default:
			return 'Comum';
	}
}

export function raridadeTone(raridade: BadgeRaridade): ChipTone {
	switch (raridade) {
		case 'rara':
			return 'info';
		case 'epica':
			return 'brand';
		case 'lendaria':
			return 'warning';
		default:
			return 'neutral';
	}
}

export function formatCreditReward(amount: number): string {
	const safe = Number.isFinite(amount) && amount > 0 ? Math.floor(amount) : 0;
	return `+${safe} Créditos`;
}

export function badgeCriteriaLabel(badge: Pick<BadgeItem, 'grantType' | 'criteriaType' | 'criteriaValue'>): string {
	if (badge.grantType === 'merit') {
		return 'Reconhecimento por mérito';
	}
	if (badge.criteriaType === 'hours_worked' && badge.criteriaValue) {
		return badge.criteriaValue === 1
			? '1 hora trabalhada'
			: `${badge.criteriaValue} horas trabalhadas`;
	}
	return 'Concessão automática';
}

export function countPinnedBadges(items: Pick<UserBadgeItem, 'isPinned'>[]): number {
	return items.filter((item) => item.isPinned).length;
}

function parseBadgeRecord(raw: unknown): BadgeItem | null {
	if (!raw || typeof raw !== 'object') return null;
	const rec = raw as Record<string, unknown>;
	if (typeof rec.id !== 'string' || typeof rec.name !== 'string') return null;
	const grantType: BadgeGrantType = rec.grant_type === 'merit' ? 'merit' : 'automatic';
	const raridade: BadgeRaridade = isBadgeRaridade(rec.raridade) ? rec.raridade : 'comum';
	const creditReward =
		typeof rec.credit_reward === 'number' && Number.isFinite(rec.credit_reward)
			? Math.max(0, Math.floor(rec.credit_reward))
			: 50;
	return {
		id: rec.id,
		name: rec.name,
		description: typeof rec.description === 'string' ? rec.description : null,
		icon: typeof rec.icon === 'string' ? rec.icon : null,
		imageUrl: typeof rec.image_url === 'string' ? rec.image_url : null,
		grantType,
		criteriaType: typeof rec.criteria_type === 'string' ? rec.criteria_type : null,
		criteriaValue:
			typeof rec.criteria_value === 'number' && Number.isFinite(rec.criteria_value)
				? Math.floor(rec.criteria_value)
				: null,
		raridade,
		creditReward
	};
}

export function parseBadgeCatalog(payload: unknown): BadgeItem[] {
	if (!Array.isArray(payload)) return [];
	return payload.map(parseBadgeRecord).filter((item): item is BadgeItem => item !== null);
}

export function parseUserBadges(payload: unknown): UserBadgeItem[] {
	if (!Array.isArray(payload)) return [];
	const items: UserBadgeItem[] = [];
	for (const raw of payload) {
		if (!raw || typeof raw !== 'object') continue;
		const rec = raw as Record<string, unknown>;
		if (
			typeof rec.id !== 'string' ||
			typeof rec.badge_id !== 'string' ||
			typeof rec.user_id !== 'string' ||
			typeof rec.awarded_at !== 'string'
		) {
			continue;
		}
		items.push({
			id: rec.id,
			badgeId: rec.badge_id,
			userId: rec.user_id,
			awardedAt: rec.awarded_at,
			justification: typeof rec.justification === 'string' ? rec.justification : null,
			isPinned: Boolean(rec.is_pinned),
			badge: parseBadgeRecord(rec.badge)
		});
	}
	return items;
}

export function parseComunidadeAwards(payload: unknown): ComunidadeBadgeAward[] {
	if (!Array.isArray(payload)) return [];
	const items: ComunidadeBadgeAward[] = [];
	for (const raw of payload) {
		if (!raw || typeof raw !== 'object') continue;
		const rec = raw as Record<string, unknown>;
		const badge = parseBadgeRecord(rec.badge);
		const userRaw = rec.user as Record<string, unknown> | undefined;
		if (
			!badge ||
			typeof rec.id !== 'string' ||
			typeof rec.awarded_at !== 'string' ||
			!userRaw ||
			typeof userRaw.id !== 'string'
		) {
			continue;
		}
		items.push({
			id: rec.id,
			badge,
			user: {
				id: userRaw.id,
				nome:
					typeof userRaw.nome === 'string' && userRaw.nome.trim()
						? userRaw.nome.trim()
						: 'Participante',
				papelConta: parsePapelConta(userRaw.papel_conta)
			},
			awardedAt: rec.awarded_at,
			isPinned: Boolean(rec.is_pinned)
		});
	}
	return items;
}

export function parseCreditSaldo(payload: unknown): number {
	return parseCreditSaldoOrNull(payload) ?? 0;
}

/**
 * Como `parseCreditSaldo`, mas devolve `null` quando o payload não traz um
 * saldo válido — usado pelo shell para exibir um fallback honesto quando a
 * consulta de Créditos falha, em vez de mostrar 0 Créditos.
 */
export function parseCreditSaldoOrNull(payload: unknown): number | null {
	if (!payload || typeof payload !== 'object') return null;
	const rec = payload as Record<string, unknown>;
	if (typeof rec.saldo !== 'number' || !Number.isFinite(rec.saldo)) return null;
	return Math.max(0, Math.floor(rec.saldo));
}
