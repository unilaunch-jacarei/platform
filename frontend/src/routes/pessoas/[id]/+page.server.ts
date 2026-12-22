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

	try {
		const [perfilResponse, meResponse] = await Promise.all([
			backendFetch(`/api/v1/usuarios/${userId}/perfil`, locals.token),
			backendFetch('/api/v1/usuarios/me', locals.token).catch(() => null)
		]);

		if (perfilResponse.status === 404) {
			error(404, 'Participante não encontrado.');
		}
		if (!perfilResponse.ok) {
			return {
				perfil: null as PerfilPublico | null,
				isSelf: false,
				aba,
				unavailable: true
			};
		}

		const meJson =
			meResponse?.ok === true
				? ((await meResponse.json().catch(() => null)) as { id?: string } | null)
				: null;
		const isSelf = typeof meJson?.id === 'string' && meJson.id === userId;

		const perfil = parsePerfilPublico(await perfilResponse.json().catch(() => null));
		if (!perfil) {
			return {
				perfil: null as PerfilPublico | null,
				isSelf,
				aba,
				unavailable: true
			};
		}

		return {
			perfil,
			isSelf,
			aba,
			unavailable: false
		};
	} catch (err) {
		if (err && typeof err === 'object' && 'status' in err) throw err;
		return {
			perfil: null as PerfilPublico | null,
			isSelf: false,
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
