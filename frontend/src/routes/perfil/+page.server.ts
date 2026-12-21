import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { parsePapelConta, type PapelConta } from '#lib/papel-conta.ts';
import { parsePresenca, type PresencaPreference } from '#lib/presenca.ts';
import { parseConexoes, type ConexoesResumo } from '#lib/conexoes.ts';
import type { ActivePonto } from '../+layout.server.ts';

export type PerfilUsuario = {
	id: string;
	email: string;
	nome: string;
	papel_conta: PapelConta;
};

function parsePerfilUsuario(payload: unknown): PerfilUsuario | null {
	if (!payload || typeof payload !== 'object') return null;
	const user = payload as Record<string, unknown>;
	if (typeof user.id !== 'string' || typeof user.email !== 'string') return null;
	return {
		id: user.id,
		email: user.email,
		nome: typeof user.nome === 'string' ? user.nome : '',
		papel_conta: parsePapelConta(user.papel_conta)
	};
}

function parseActivePonto(payload: unknown): ActivePonto | null {
	if (!payload || typeof payload !== 'object') return null;
	const entry = payload as Record<string, unknown>;
	if (typeof entry.board_id !== 'string') return null;
	return {
		boardId: entry.board_id,
		boardTitle: typeof entry.board_title === 'string' ? entry.board_title : null,
		startedAt: typeof entry.started_at === 'string' ? entry.started_at : ''
	};
}

export const load: PageServerLoad = async ({ locals }) => {
	if (!locals.token) redirect(303, '/login');

	try {
		const [response, presencaResponse, activeResponse, conexoesResponse] = await Promise.all([
			backendFetch('/api/v1/usuarios/me', locals.token),
			backendFetch('/api/v1/usuarios/me/presenca', locals.token).catch(() => null),
			backendFetch('/api/v1/ponto/ativo', locals.token).catch(() => null),
			// Conexões são tolerantes: uma falha aqui nunca derruba o Currículo Vivo.
			backendFetch('/api/v1/usuarios/me/conexoes', locals.token).catch(() => null)
		]);
		const conexoes =
			conexoesResponse?.ok === true
				? parseConexoes(await conexoesResponse.json().catch(() => null))
				: null;
		const presenca =
			presencaResponse?.ok === true
				? (parsePresenca(await presencaResponse.json().catch(() => null)) ?? 'online')
				: ('online' as PresencaPreference);
		const activePonto =
			activeResponse?.ok === true
				? parseActivePonto(await activeResponse.json().catch(() => null))
				: null;

		if (!response.ok) {
			return {
				usuario: null as PerfilUsuario | null,
				unavailable: response.status >= 500,
				presenca,
				activePonto,
				conexoes
			};
		}

		const usuario = parsePerfilUsuario(await response.json().catch(() => null));
		return { usuario, unavailable: false, presenca, activePonto, conexoes };
	} catch {
		return {
			usuario: null as PerfilUsuario | null,
			unavailable: true,
			presenca: 'online' as PresencaPreference,
			activePonto: null as ActivePonto | null,
			conexoes: null as ConexoesResumo | null
		};
	}
};

/** Ações do form de Conexões na lista do Currículo Vivo (`?/seguir` e `?/deixar_de_seguir`). */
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
		const response = await backendFetch(
			`/api/v1/usuarios/${usuarioId}/seguir`,
			locals.token,
			{ method: deixarDeSeguir ? 'DELETE' : 'POST' }
		);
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
