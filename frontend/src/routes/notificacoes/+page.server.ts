import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import {
	fetchNotificacoes,
	marcarNotificacaoLida,
	marcarTodasNotificacoesLidas
} from '#lib/server/notificacoes.ts';

function requireToken(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

export const load: PageServerLoad = async ({ locals }) => {
	const auth = requireToken(locals.token);
	const page = await fetchNotificacoes(auth);

	return {
		page,
		unavailable: page === null
	};
};

export const actions: Actions = {
	more: async ({ request, locals }) => {
		const auth = requireToken(locals.token);
		const form = await request.formData();
		const cursor = String(form.get('cursor') ?? '').trim();

		if (!cursor) {
			return fail(400, { error: 'Não foi possível carregar mais notificações.' });
		}

		const page = await fetchNotificacoes(auth, { cursor });
		if (!page) {
			return fail(503, {
				error: 'Não foi possível carregar mais notificações. Tente novamente.'
			});
		}

		return {
			moreItems: page.items,
			nextCursor: page.next_cursor,
			hasMore: page.has_more
		};
	},

	marcarLida: async ({ request, locals }) => {
		const auth = requireToken(locals.token);
		const form = await request.formData();
		const id = String(form.get('id') ?? '').trim();

		if (!id) {
			return fail(400, { error: 'Não foi possível marcar a notificação como lida.' });
		}

		const resultado = await marcarNotificacaoLida(auth, id);
		if (!resultado.ok) {
			return fail(503, {
				error: 'Não foi possível marcar a notificação como lida. Tente novamente.'
			});
		}

		return { notificacao: resultado.notificacao };
	},

	marcarTodas: async ({ locals }) => {
		const auth = requireToken(locals.token);
		const ok = await marcarTodasNotificacoesLidas(auth);

		if (!ok) {
			return fail(503, {
				error: 'Não foi possível marcar todas as notificações como lidas. Tente novamente.'
			});
		}

		return { todasLidas: true };
	}
};
