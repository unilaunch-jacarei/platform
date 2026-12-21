import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parsePapelConta, type PapelConta } from '#lib/papel-conta.ts';
import { parsePresenca, type PresencaPreference } from '#lib/presenca.ts';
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
		const [response, presencaResponse, activeResponse] = await Promise.all([
			backendFetch('/api/v1/usuarios/me', locals.token),
			backendFetch('/api/v1/usuarios/me/presenca', locals.token).catch(() => null),
			backendFetch('/api/v1/ponto/ativo', locals.token).catch(() => null)
		]);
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
				activePonto
			};
		}

		const usuario = parsePerfilUsuario(await response.json().catch(() => null));
		return { usuario, unavailable: false, presenca, activePonto };
	} catch {
		return {
			usuario: null as PerfilUsuario | null,
			unavailable: true,
			presenca: 'online' as PresencaPreference,
			activePonto: null as ActivePonto | null
		};
	}
};
