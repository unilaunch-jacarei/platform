import { fail, redirect } from '@sveltejs/kit';
import type { Actions } from './$types';

export const actions: Actions = {
	default: async ({ request, cookies }) => {
		const tema = (await request.formData()).get('tema');
		if (tema !== 'claro' && tema !== 'escuro') return fail(400, { erro: 'Tema inválido.' });
		cookies.set('tema', tema, { path: '/', maxAge: 31536000 });
		redirect(303, '/configuracoes');
	}
};
