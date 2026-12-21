import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import {
	parseBadgeAba,
	parseBadgeCatalog,
	parseComunidadeAwards,
	parseCreditSaldo,
	parseUserBadges,
	type BadgeItem,
	type ComunidadeBadgeAward,
	type UserBadgeItem
} from '#lib/badges.ts';

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token) redirect(303, '/login');
	const aba = parseBadgeAba(url.searchParams.get('aba'));

	try {
		const [catalogoRes, minhasRes, comunidadeRes, saldoRes] = await Promise.all([
			backendFetch('/api/v1/badges', locals.token),
			backendFetch('/api/v1/badges/me', locals.token),
			backendFetch('/api/v1/badges/comunidade', locals.token),
			backendFetch('/api/v1/creditos/saldo', locals.token).catch(() => null)
		]);

		const unavailable =
			catalogoRes.status >= 500 || minhasRes.status >= 500 || comunidadeRes.status >= 500;

		const catalogo: BadgeItem[] = catalogoRes.ok
			? parseBadgeCatalog(await catalogoRes.json().catch(() => null))
			: [];
		const minhas: UserBadgeItem[] = minhasRes.ok
			? parseUserBadges(await minhasRes.json().catch(() => null))
			: [];
		const comunidade: ComunidadeBadgeAward[] = comunidadeRes.ok
			? parseComunidadeAwards(await comunidadeRes.json().catch(() => null))
			: [];
		const saldo =
			saldoRes?.ok === true ? parseCreditSaldo(await saldoRes.json().catch(() => null)) : 0;

		return {
			aba,
			catalogo,
			minhas,
			comunidade,
			saldo,
			unavailable
		};
	} catch {
		return {
			aba,
			catalogo: [] as BadgeItem[],
			minhas: [] as UserBadgeItem[],
			comunidade: [] as ComunidadeBadgeAward[],
			saldo: 0,
			unavailable: true
		};
	}
};

export const actions: Actions = {
	pin: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const userBadgeId = String(formData.get('user_badge_id') ?? '').trim();
		const isPinned = String(formData.get('is_pinned') ?? '') === 'true';

		if (!UUID_PATTERN.test(userBadgeId)) {
			return fail(400, { error: 'Conquista inválida.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/badges/me/${userBadgeId}/pin`,
				locals.token,
				{
					method: 'PATCH',
					body: JSON.stringify({ is_pinned: isPinned })
				}
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(
						response,
						'Não foi possível atualizar o destaque desta Badge agora.'
					)
				});
			}
			return {
				success: true,
				message: isPinned
					? 'Badge fixada em destaque.'
					: 'Badge removida dos destaques.'
			};
		} catch {
			return fail(503, {
				error: 'Serviço indisponível ao atualizar destaque. Tente novamente.'
			});
		}
	}
};
