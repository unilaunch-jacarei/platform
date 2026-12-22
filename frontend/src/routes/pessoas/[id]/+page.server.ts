import { error, fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { CONEXOES_DEPENDENCY } from '#lib/conexoes.ts';
import { parsePerfilAba, parsePerfilPublico, type PerfilPublico } from '#lib/perfil.ts';

export const load: PageServerLoad = async ({ depends, params, locals, url }) => {
	if (!locals.token) redirect(303, '/login');
	depends(CONEXOES_DEPENDENCY);
	const userId = params.id.trim();
	if (!UUID_PATTERN.test(userId)) {
		error(404, 'Participante não encontrado.');
	}
	const aba = parsePerfilAba(url.searchParams.get('aba'));
	if (userId.toLowerCase() === locals.user?.id) {
		redirect(303, aba === 'visao-geral' ? '/perfil' : `/perfil?aba=${aba}`);
	}

	try {
		const perfilResponse = await backendFetch(`/api/v1/usuarios/${userId}/perfil`, locals.token);

		if (perfilResponse.status === 404) {
			error(404, 'Participante não encontrado.');
		}
		const perfil = perfilResponse.ok
			? parsePerfilPublico(await perfilResponse.json().catch(() => null))
			: null;
		return {
			perfil,
			aba,
			unavailable: !perfil
		};
	} catch (err) {
		if (err && typeof err === 'object' && 'status' in err) throw err;
		return {
			perfil: null as PerfilPublico | null,
			aba,
			unavailable: true
		};
	}
};

async function seguir(
	locals: App.Locals,
	id: FormDataEntryValue | null,
	deixarDeSeguir: boolean
) {
	if (!locals.token) redirect(303, '/login');
	const usuarioId = String(id ?? '').trim();
	if (!UUID_PATTERN.test(usuarioId)) {
		return fail(400, { error: 'Participante inválido.' });
	}
	try {
		const response = await backendFetch(`/api/v1/usuarios/${usuarioId}/seguir`, locals.token, {
			method: deixarDeSeguir ? 'DELETE' : 'POST'
		});
		if (!response.ok) {
			return fail(response.status, {
				error: await backendError(
					response,
					deixarDeSeguir
						? 'Não foi possível deixar de seguir agora.'
						: 'Não foi possível seguir agora.'
				)
			});
		}
	} catch {
		return fail(503, {
			error: 'Não foi possível atualizar a Conexão agora. Tente novamente.'
		});
	}
	return {
		message: deixarDeSeguir ? 'Você deixou de seguir.' : 'Agora você segue esta pessoa.',
		success: true
	};
}

export const actions: Actions = {
	seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguir(locals, formData.get('usuario_id'), false);
	},
	deixar_de_seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguir(locals, formData.get('usuario_id'), true);
	}
};
