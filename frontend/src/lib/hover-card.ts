/**
 * Helpers puros do Card de Perfil flutuante (`GET /api/v1/usuarios/{id}/hover-card`).
 *
 * O payload é leve: nunca contém e-mail e a Presença já chega filtrada pelo
 * backend (modo Invisível e regras de vínculo). O componente reutilizável
 * `ProfileHoverCard` usa estes helpers para parsear, posicionar e limitar as
 * Badges fixadas exibidas.
 */

import { MAX_PINNED_BADGES, parseUserBadges, type BadgeRaridade } from '#lib/badges.ts';
import {
	parseCosmeticosEquipados,
	type CosmeticosEquipados
} from '#lib/cosmeticos.ts';
import { parsePerfilPresenca, type PerfilPresenca, type PerfilVinculo } from '#lib/perfil.ts';
import { parsePapelConta, type PapelConta } from '#lib/papel-conta.ts';

export const HOVER_CARD_FOCUS_FALLBACK = Symbol('Card de Perfil focus fallback');

export const HOVER_OPEN_DELAY_MS = 250;
export const HOVER_CLOSE_DELAY_MS = 150;
export const HOVER_CARD_OFFSET = 10;
export const HOVER_CARD_MARGIN = 12;

export type HoverCardContadores = {
	seguindo: number;
	seguidores: number;
};

export type HoverCardBadge = {
	id: string;
	name: string;
	description: string | null;
	icon: string | null;
	imageUrl: string | null;
	raridade: BadgeRaridade;
};

export type HoverCardData = {
	id: string;
	nome: string;
	papelConta: PapelConta;
	presenca: PerfilPresenca;
	cosmeticosEquipados: CosmeticosEquipados;
	badgesDestaque: HoverCardBadge[];
	totalBadges: number;
	contadores: HoverCardContadores;
	vinculo: PerfilVinculo;
};

export type HoverCardRect = {
	top: number;
	left: number;
	width: number;
	height: number;
};

export type HoverCardPosition = {
	top: number;
	left: number;
	placement: 'top' | 'bottom';
};

export type ClampHoverCardInput = {
	trigger: HoverCardRect;
	card: { width: number; height: number };
	viewport: { width: number; height: number };
	offset?: number;
	margin?: number;
};

function asRecord(value: unknown): Record<string, unknown> | null {
	return value && typeof value === 'object' && !Array.isArray(value)
		? (value as Record<string, unknown>)
		: null;
}

function asNonNegativeInt(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}

export function hoverCardHref(userId: string): string {
	return `/pessoas/${encodeURIComponent(userId)}`;
}

export function parseHoverCard(payload: unknown): HoverCardData | null {
	const rec = asRecord(payload);
	if (!rec || typeof rec.id !== 'string' || !rec.id.trim()) return null;

	const contadores = asRecord(rec.contadores);
	const vinculo = asRecord(rec.vinculo);

	const parsedBadges = Array.isArray(rec.badges_destaque)
		? parseUserBadges(rec.badges_destaque)
		: [];
	const badgesDestaque: HoverCardBadge[] = [];
	for (const item of parsedBadges) {
		if (!item.badge) continue;
		badgesDestaque.push({
			id: item.id,
			name: item.badge.name,
			description: item.badge.description,
			icon: item.badge.icon,
			imageUrl: item.badge.imageUrl,
			raridade: item.badge.raridade
		});
		if (badgesDestaque.length >= MAX_PINNED_BADGES) break;
	}

	return {
		id: rec.id.trim(),
		nome: typeof rec.nome === 'string' ? rec.nome.trim() : '',
		papelConta: parsePapelConta(rec.papel_conta),
		presenca: parsePerfilPresenca(rec.presenca),
		cosmeticosEquipados: parseCosmeticosEquipados(rec.cosmeticos_equipados),
		badgesDestaque,
		totalBadges:
			typeof rec.total_badges === 'number'
				? asNonNegativeInt(rec.total_badges)
				: badgesDestaque.length,
		contadores: {
			seguindo: asNonNegativeInt(contadores?.seguindo),
			seguidores: asNonNegativeInt(contadores?.seguidores)
		},
		vinculo: {
			seguindo: vinculo?.seguindo === true,
			meSegue: vinculo?.me_segue === true,
			colegas: vinculo?.colegas === true
		}
	};
}

/**
 * Posiciona o card abaixo do gatilho (ou acima quando não cabe embaixo),
 * mantendo-o integralmente dentro do viewport com uma margem segura.
 */
export function clampHoverCardPosition({
	trigger,
	card,
	viewport,
	offset = HOVER_CARD_OFFSET,
	margin = HOVER_CARD_MARGIN
}: ClampHoverCardInput): HoverCardPosition {
	const below = trigger.top + trigger.height + offset;
	const above = trigger.top - card.height - offset;
	const fitsBelow = below + card.height <= viewport.height - margin;
	const fitsAbove = above >= margin;

	let placement: 'top' | 'bottom' = 'bottom';
	let rawTop = below;
	if (!fitsBelow && fitsAbove) {
		placement = 'top';
		rawTop = above;
	}

	const maxTop = Math.max(margin, viewport.height - card.height - margin);
	const top = Math.min(Math.max(rawTop, margin), maxTop);

	const centeredLeft = trigger.left + trigger.width / 2 - card.width / 2;
	const maxLeft = Math.max(margin, viewport.width - card.width - margin);
	const left = Math.min(Math.max(centeredLeft, margin), maxLeft);

	return { top, left, placement };
}
