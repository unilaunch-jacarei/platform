import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { CONEXOES_DEPENDENCY, parseConexoes, type ConexoesResumo } from '#lib/conexoes.ts';
import { parsePerfilAba, parsePerfilPublico, type PerfilPublico } from '#lib/perfil.ts';
import {
	parseSocialHistory,
	SOCIAL_HISTORY_DEPENDENCY,
	SOCIAL_HISTORY_PAGE_SIZE,
	validatePostContent
} from '#lib/social.ts';

type MeResponse = {
	id: string;
	email: string;
};

const PUBLICACAO_COOKIE = 'perfil_publicacao_criada';

function parseMe(payload: unknown): MeResponse | null {
	if (!payload || typeof payload !== 'object') return null;
	const rec = payload as Record<string, unknown>;
	if (typeof rec.id !== 'string' || typeof rec.email !== 'string') return null;
	return { id: rec.id, email: rec.email };
}

export const load: PageServerLoad = async ({ cookies, depends, locals, url }) => {
	depends(CONEXOES_DEPENDENCY);
	if (!locals.token) redirect(303, '/login');
	const aba = parsePerfilAba(url.searchParams.get('aba'));
	const paginaParam = aba === 'atividade' ? Number(url.searchParams.get('pagina')) : 0;
	const paginaPublicacoes = Number.isSafeInteger(paginaParam) && paginaParam > 0 ? paginaParam : 1;
	if (aba === 'atividade') depends(SOCIAL_HISTORY_DEPENDENCY);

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

		const [perfilResponse, historicoPublicacoes] = await Promise.all([
			backendFetch(`/api/v1/usuarios/${me.id}/perfil`, locals.token),
			aba === 'atividade'
				? backendFetch(
						`/api/v1/social/posts/history?limit=${SOCIAL_HISTORY_PAGE_SIZE}&page=${paginaPublicacoes}`,
						locals.token
					)
						.then(async (response) => (response.ok ? parseSocialHistory(await response.json()) : null))
						.catch(() => null)
				: Promise.resolve(null)
		]);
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
		const publicacaoCriada = aba === 'atividade' && cookies.get(PUBLICACAO_COOKIE) === me.id;
		if (publicacaoCriada) cookies.delete(PUBLICACAO_COOKIE, { path: '/perfil' });
		return {
			perfil,
			email: me.email,
			conexoes,
			historicoPublicacoes,
			paginaPublicacoes,
			publicacaoCriada,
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
	publicar: async ({ cookies, request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const content = String(formData.get('content') ?? '');
		const rawBoardId = String(formData.get('board_id') ?? '').trim();
		const draft = { content, boardId: rawBoardId };
		const validation = validatePostContent(content);
		if (!validation.ok) {
			return fail(400, { error: validation.error, draft });
		}

		const escolhaProjeto = 'Escolha outro Projeto ou publique para toda a comunidade.';
		if (rawBoardId && !UUID_PATTERN.test(rawBoardId)) {
			return fail(400, { error: `Projeto inválido. ${escolhaProjeto}`, draft });
		}

		try {
			const response = await backendFetch('/api/v1/social/posts', locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ content: validation.value, board_id: rawBoardId || null })
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível publicar agora.', {
						403: `Você precisa ser Membro do Projeto para publicar nele. ${escolhaProjeto}`,
						404: `Projeto indisponível. ${escolhaProjeto}`
					}),
					draft
				});
			}
		} catch {
			return fail(503, { error: 'Serviço indisponível ao publicar. Tente novamente.', draft });
		}
		if (!request.headers.get('accept')?.includes('application/json') && locals.user) {
			cookies.set(PUBLICACAO_COOKIE, locals.user.id, { path: '/perfil', maxAge: 60 });
			redirect(303, '/perfil?aba=atividade');
		}
		return { success: true };
	},
	seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguir(locals, formData.get('usuario_id'), false);
	},
	deixar_de_seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguir(locals, formData.get('usuario_id'), true);
	}
};
