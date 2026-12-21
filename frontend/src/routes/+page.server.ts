import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { parseActivityFeed, parseActivityTab, type ActivityItem } from '#lib/atividade.ts';
import { parseConexoes } from '#lib/conexoes.ts';

async function loadFollowingIds(token: string): Promise<string[]> {
	try {
		const response = await backendFetch('/api/v1/usuarios/me/conexoes', token);
		if (!response.ok) return [];
		const resumo = parseConexoes(await response.json().catch(() => null));
		return resumo ? resumo.seguindo.map((usuario) => usuario.id) : [];
	} catch {
		return [];
	}
}

export const load: PageServerLoad = async ({ locals, url }) => {
	if (!locals.token) redirect(303, '/login');

	const activeTab = parseActivityTab(url.searchParams.get('aba'));
	const currentUserId = locals.user?.id ?? locals.userId ?? null;
	const serverNow = Date.now();

	const followingPromise = loadFollowingIds(locals.token);

	try {
		const response = await backendFetch('/api/v1/atividade?limit=50', locals.token);
		const followingIds = await followingPromise;

		if (!response.ok) {
			return {
				atividade: [] as ActivityItem[],
				followingIds,
				currentUserId,
				activeTab,
				serverNow,
				unavailable: true,
				invalid: false
			};
		}

		const atividade = parseActivityFeed(await response.json().catch(() => null));
		return {
			atividade: atividade ?? [],
			followingIds,
			currentUserId,
			activeTab,
			serverNow,
			unavailable: false,
			invalid: atividade === null
		};
	} catch {
		const followingIds = await followingPromise;
		return {
			atividade: [] as ActivityItem[],
			followingIds,
			currentUserId,
			activeTab,
			serverNow,
			unavailable: true,
			invalid: false
		};
	}
};
