import type { LayoutServerLoad } from './$types';
import { fetchNotificacaoContagem } from '#lib/server/notificacoes.ts';

export const load: LayoutServerLoad = async ({ locals, depends }) => {
	depends('app:notificacoes');
	const notificacoesNaoLidas = locals.token
		? await fetchNotificacaoContagem(locals.token)
		: null;

	return {
		user: locals.user ?? null,
		userId: locals.user?.id ?? null,
		notificacoesNaoLidas
	};
};
