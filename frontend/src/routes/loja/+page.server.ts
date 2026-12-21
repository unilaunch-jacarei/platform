import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { isCategoriaCosmetico } from '#lib/cosmeticos.ts';
import {
	parseCosmeticoItem,
	parseLojaCatalogo,
	parseLojaCategoriaFiltro,
	type CosmeticoLojaItem
} from '#lib/loja.ts';

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token) redirect(303, '/login');
	const categoria = parseLojaCategoriaFiltro(url.searchParams.get('categoria'));

	try {
		const response = await backendFetch('/api/v1/loja/cosmeticos', locals.token);
		const catalogo = response.ok
			? parseLojaCatalogo(await response.json().catch(() => null))
			: { saldo: 0, items: [] as CosmeticoLojaItem[] };
		const unavailable = response.status >= 500 || (response.status >= 400 && !response.ok);

		return {
			categoria,
			saldo: catalogo.saldo,
			items: catalogo.items,
			userId: locals.user?.id ?? '',
			userName: locals.user?.nome ?? 'Você',
			unavailable
		};
	} catch {
		return {
			categoria,
			saldo: 0,
			items: [] as CosmeticoLojaItem[],
			userId: locals.user?.id ?? '',
			userName: locals.user?.nome ?? 'Você',
			unavailable: true
		};
	}
};

export const actions: Actions = {
	comprar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const cosmeticoId = String(formData.get('cosmetico_id') ?? '').trim();

		if (!UUID_PATTERN.test(cosmeticoId)) {
			return fail(400, { error: 'Cosmético inválido.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/loja/cosmeticos/${cosmeticoId}/comprar`,
				locals.token,
				{ method: 'POST' }
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(
						response,
						'Não foi possível concluir a compra deste Cosmético agora.'
					)
				});
			}

			const payload = await response.json().catch(() => null);
			const rec = payload && typeof payload === 'object' ? (payload as Record<string, unknown>) : null;
			const item = parseCosmeticoItem(rec?.item);
			const alreadyOwned = Boolean(rec?.already_owned);
			const nome = item?.nome ?? 'Cosmético';

			return {
				success: true,
				message: alreadyOwned
					? `${nome} já está no seu inventário.`
					: `${nome} comprado! Agora é só equipar para exibir no seu perfil.`
			};
		} catch {
			return fail(503, {
				error: 'Serviço indisponível ao concluir a compra. Tente novamente.'
			});
		}
	},

	equipar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const categoria = String(formData.get('categoria') ?? '').trim();
		const rawCosmeticoId = String(formData.get('cosmetico_id') ?? '').trim();
		const cosmeticoId = rawCosmeticoId.length > 0 ? rawCosmeticoId : null;

		if (!isCategoriaCosmetico(categoria)) {
			return fail(400, { error: 'Categoria de Cosmético inválida.' });
		}
		if (cosmeticoId !== null && !UUID_PATTERN.test(cosmeticoId)) {
			return fail(400, { error: 'Cosmético inválido.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/loja/equipamentos/${encodeURIComponent(categoria)}`,
				locals.token,
				{
					method: 'PUT',
					body: JSON.stringify({ cosmetico_id: cosmeticoId })
				}
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(
						response,
						'Não foi possível atualizar seu equipamento agora.'
					)
				});
			}

			return {
				success: true,
				message:
					cosmeticoId === null
						? 'Cosmético desequipado do seu perfil.'
						: 'Cosmético equipado no seu perfil.'
			};
		} catch {
			return fail(503, {
				error: 'Serviço indisponível ao atualizar equipamento. Tente novamente.'
			});
		}
	}
};
