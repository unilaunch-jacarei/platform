import { invalidate } from '$app/navigation';
import { SvelteMap } from 'svelte/reactivity';
import { CONEXOES_DEPENDENCY } from '#lib/conexoes.ts';
import { parseHoverCard, type HoverCardData } from '#lib/hover-card.ts';
import { parsePerfilPresenca } from '#lib/perfil.ts';

const CACHE_TTL_MS = 30_000;
type CacheEntry = { data: HoverCardData; expiresAt: number };
const cache = new SvelteMap<string, CacheEntry>();
const pending = new Map<string, Promise<HoverCardData | null>>();

function cacheKey(viewerId: string | null, userId: string): string {
	return JSON.stringify([viewerId, userId]);
}

export function cachedHoverCard(viewerId: string | null, userId: string): HoverCardData | null {
	return cache.get(cacheKey(viewerId, userId))?.data ?? null;
}

export function loadHoverCard(viewerId: string | null, userId: string): Promise<HoverCardData | null> {
	const key = cacheKey(viewerId, userId);
	const cached = cache.get(key);
	if (cached && cached.expiresAt > Date.now()) return Promise.resolve(cached.data);
	const inFlight = pending.get(key);
	if (inFlight) return inFlight;

	const request = fetch(`/api/hover-card/${encodeURIComponent(userId)}`, {
		headers: { accept: 'application/json' }
	})
		.then(async (response) => {
			const data = response.ok ? parseHoverCard(await response.json().catch(() => null)) : null;
			if (pending.get(key) !== request) return pending.get(key) ?? cache.get(key)?.data ?? null;
			if (data) cache.set(key, { data, expiresAt: Date.now() + CACHE_TTL_MS });
			return data;
		})
		.catch(() => null)
		.finally(() => {
			if (pending.get(key) === request) pending.delete(key);
		});

	pending.set(key, request);
	return request;
}

export async function atualizarConexao(
	viewerId: string | null,
	usuarioId: string,
	seguindo: boolean
): Promise<void> {
	const response = await fetch(`/api/seguir/${encodeURIComponent(usuarioId)}`, {
		method: seguindo ? 'POST' : 'DELETE'
	});
	if (!response.ok) throw new Error('Não foi possível atualizar a Conexão.');

	const result = (await response.json().catch(() => null)) as { seguindo?: boolean } | null;
	const atual = typeof result?.seguindo === 'boolean' ? result.seguindo : seguindo;
	const key = cacheKey(viewerId, usuarioId);
	const previous = cache.get(key)?.data;
	const refreshCard = previous !== undefined || pending.has(key);
	// Uma leitura iniciada antes da mutação pode trazer o vínculo anterior.
	pending.delete(key);
	if (previous) {
		cache.set(key, {
			data: {
				...previous,
				vinculo: { ...previous.vinculo, seguindo: atual },
				presenca: atual ? previous.presenca : parsePerfilPresenca(null),
				contadores: {
					...previous.contadores,
					seguidores: Math.max(
						0,
						previous.contadores.seguidores + Number(atual) - Number(previous.vinculo.seguindo)
					)
				}
			},
			expiresAt: 0
		});
	}
	if (refreshCard) void loadHoverCard(viewerId, usuarioId);
	await invalidate(CONEXOES_DEPENDENCY);
}
