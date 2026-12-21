import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parsePapelConta, type PapelConta } from '#lib/papel-conta.ts';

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

export const load: PageServerLoad = async ({ locals }) => {
	if (!locals.token) redirect(303, '/login');

	try {
		const response = await backendFetch('/api/v1/usuarios/me', locals.token);
		if (!response.ok) {
			return { usuario: null as PerfilUsuario | null, unavailable: response.status >= 500 };
		}

		const usuario = parsePerfilUsuario(await response.json().catch(() => null));
		return { usuario, unavailable: false };
	} catch {
		return { usuario: null as PerfilUsuario | null, unavailable: true };
	}
};
