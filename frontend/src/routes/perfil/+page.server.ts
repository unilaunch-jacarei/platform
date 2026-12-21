import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { parseConexoes, type ConexoesResumo } from '#lib/conexoes.ts';
import { parsePerfilAba, parsePerfilPublico, type PerfilPublico } from '#lib/perfil.ts';

type MeResponse = {
	id: string;
	email: string;
};

function parseMe(payload: unknown): MeResponse | null {
	if (!payload || typeof payload !== 'object') return null;
	const rec = payload as Record<string, unknown>;
	if (typeof rec.id !== 'string' || typeof rec.email !== 'string') return null;
	return { id: rec.id, email: rec.email };
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token) redirect(303, '/login');
	const aba = parsePerfilAba(url.searchParams.get('aba'));

	try {
		const [meResponse, conexoesResponse] = await Promise.all([
			backendFetch('/api/v1/usuarios/me', locals.token),
			backendFetch('/api/v1/usuarios/me/conexoes', locals.token).catch(() => null)
		]);

		const conexoes =
			conexoesResponse?.ok === true
				? parseConexoes(await conexoesResponse.json().catch(() => null))
				: null;

		if (!meResponse.ok) {
			return {
				perfil: null as PerfilPublico | null,
				email: null as string | null,
				conexoes,
				aba,
				unavailable: meResponse.status >= 500
			};
		}

		const me = parseMe(await meResponse.json().catch(() => null));
		if (!me) {
			return {
				perfil: null as PerfilPublico | null,
				email: null as string | null,
				conexoes,
				aba,
				unavailable: true
			};
		}

		const perfilResponse = await backendFetch(`/api/v1/usuarios/${me.id}/perfil`, locals.token);
		if (!perfilResponse.ok) {
			return {
				perfil: null as PerfilPublico | null,
				email: me.email,
				conexoes,
				aba,
				unavailable: perfilResponse.status >= 500
			};
		}

		const perfil = parsePerfilPublico(await perfilResponse.json().catch(() => null));
		return {
			perfil,
			email: me.email,
			conexoes,
			aba,
			unavailable: false
		};
	} catch {
		return {
			perfil: null as PerfilPublico | null,
			email: null as string | null,
			conexoes: null as ConexoesResumo | null,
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
