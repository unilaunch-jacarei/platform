import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import {
	parseActivityFeed,
	parseActivityTab,
	type ActivityItem
} from '#lib/atividade.ts';
import { CONEXOES_DEPENDENCY, parseConexoes } from '#lib/conexoes.ts';
import {
	parseSocialPost,
	parseSocialPosts,
	socialFilterForTab,
	validateCommentContent,
	validatePostContent,
	type SocialFeedFilter,
	type SocialPost
} from '#lib/social.ts';

type ActivityLoad = {
	items: ActivityItem[];
	unavailable: boolean;
	invalid: boolean;
};

type SocialLoad = {
	posts: SocialPost[];
	unavailable: boolean;
	invalid: boolean;
};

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

async function loadActivity(token: string): Promise<ActivityLoad> {
	try {
		const response = await backendFetch('/api/v1/atividade?limit=50', token);
		if (!response.ok) {
			return { items: [], unavailable: true, invalid: false };
		}
		const atividade = parseActivityFeed(await response.json().catch(() => null));
		return {
			items: atividade ?? [],
			unavailable: false,
			invalid: atividade === null
		};
	} catch {
		return { items: [], unavailable: true, invalid: false };
	}
}

async function loadSocialPosts(
	token: string,
	filtro: SocialFeedFilter | null
): Promise<SocialLoad> {
	if (!filtro) {
		return { posts: [], unavailable: false, invalid: false };
	}
	try {
		const response = await backendFetch(
			`/api/v1/social/posts?filtro=${filtro}&limit=50`,
			token
		);
		if (!response.ok) {
			return { posts: [], unavailable: true, invalid: false };
		}
		const posts = parseSocialPosts(await response.json().catch(() => null));
		return {
			posts: posts ?? [],
			unavailable: false,
			invalid: posts === null
		};
	} catch {
		return { posts: [], unavailable: true, invalid: false };
	}
}

type LinkedPost =
	| { status: 'visible'; post: SocialPost }
	| { status: 'missing' | 'unavailable' };

async function loadLinkedPost(token: string, postId: string): Promise<LinkedPost> {
	if (!UUID_PATTERN.test(postId)) return { status: 'missing' };
	try {
		const response = await backendFetch(`/api/v1/social/posts/${postId}`, token);
		if (response.status === 404) return { status: 'missing' };
		if (!response.ok) return { status: 'unavailable' };
		const post = parseSocialPost(await response.json());
		return post ? { status: 'visible', post } : { status: 'unavailable' };
	} catch {
		return { status: 'unavailable' };
	}
}

export const load: PageServerLoad = async ({ depends, locals, setHeaders, url }) => {
	if (!locals.token) redirect(303, '/login');
	depends(CONEXOES_DEPENDENCY);

	const linkedPostId = url.searchParams.get('post');
	const activeTab =
		linkedPostId === null ? parseActivityTab(url.searchParams.get('aba')) : 'publicacoes';
	const currentUserId = locals.user?.id ?? locals.userId ?? null;
	const isModerator = locals.user?.is_superuser === true;
	const serverNow = Date.now();

	if (linkedPostId !== null) {
		setHeaders({ 'cache-control': 'private, no-store' });
		return {
			activeTab,
			currentUserId,
			serverNow,
			isModerator,
			linkedPost: await loadLinkedPost(locals.token, linkedPostId)
		};
	}

	const [activity, social, followingIds] = await Promise.all([
		loadActivity(locals.token),
		loadSocialPosts(locals.token, socialFilterForTab(activeTab)),
		loadFollowingIds(locals.token)
	]);

	return {
		atividade: activity.items,
		followingIds,
		currentUserId,
		activeTab,
		serverNow,
		unavailable: activity.unavailable,
		invalid: activity.invalid,
		socialPosts: social.posts,
		socialUnavailable: social.unavailable,
		socialInvalid: social.invalid,
		linkedPost: null,
		isModerator
	};
};

async function handlePostLike(locals: App.Locals, request: Request, curtir: boolean) {
	if (!locals.token) redirect(303, '/login');
	const formData = await request.formData();
	const postId = String(formData.get('post_id') ?? '').trim();
	if (!UUID_PATTERN.test(postId)) {
		return fail(400, {
			socialAction: 'curtir',
			postId,
			error: 'Publicação inválida.'
		});
	}
	try {
		const response = await backendFetch(
			`/api/v1/social/posts/${postId}/like`,
			locals.token,
			{ method: curtir ? 'POST' : 'DELETE' }
		);
		if (!response.ok) {
			return fail(response.status, {
				socialAction: 'curtir',
				postId,
				error: await backendError(
					response,
					curtir
						? 'Não foi possível curtir agora.'
						: 'Não foi possível remover a curtida agora.'
				)
			});
		}
		return { socialAction: 'curtir', success: true, postId };
	} catch {
		return fail(503, {
			socialAction: 'curtir',
			postId,
			error: 'Serviço indisponível ao atualizar a curtida. Tente novamente.'
		});
	}
}

async function handlePostSave(locals: App.Locals, request: Request, salvar: boolean) {
	if (!locals.token) redirect(303, '/login');
	const formData = await request.formData();
	const postId = String(formData.get('post_id') ?? '').trim();
	if (!UUID_PATTERN.test(postId)) {
		return fail(400, {
			socialAction: 'salvar',
			postId,
			error: 'Publicação inválida.'
		});
	}
	try {
		const response = await backendFetch(
			`/api/v1/social/posts/${postId}/save`,
			locals.token,
			{ method: salvar ? 'POST' : 'DELETE' }
		);
		if (!response.ok) {
			return fail(response.status, {
				socialAction: 'salvar',
				postId,
				error: await backendError(
					response,
					salvar
						? 'Não foi possível salvar agora.'
						: 'Não foi possível remover dos salvos agora.'
				)
			});
		}
		return { socialAction: 'salvar', success: true, postId };
	} catch {
		return fail(503, {
			socialAction: 'salvar',
			postId,
			error: 'Serviço indisponível ao atualizar os salvos. Tente novamente.'
		});
	}
}

export const actions: Actions = {
	publicar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const validation = validatePostContent(String(formData.get('content') ?? ''));
		if (!validation.ok) {
			return fail(400, { socialAction: 'publicar', error: validation.error });
		}

		const rawBoardId = String(formData.get('board_id') ?? '').trim();
		let boardId: string | null = null;
		if (rawBoardId.length > 0) {
			if (!UUID_PATTERN.test(rawBoardId)) {
				return fail(400, {
					socialAction: 'publicar',
					error: 'Projeto inválido.'
				});
			}
			boardId = rawBoardId;
		}

		try {
			const response = await backendFetch('/api/v1/social/posts', locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({ content: validation.value, board_id: boardId })
			});
			if (!response.ok) {
				return fail(response.status, {
					socialAction: 'publicar',
					error: await backendError(
						response,
						'Não foi possível publicar agora.'
					)
				});
			}
			return { socialAction: 'publicar', success: true, message: 'Publicação criada.' };
		} catch {
			return fail(503, {
				socialAction: 'publicar',
				error: 'Serviço indisponível ao publicar. Tente novamente.'
			});
		}
	},

	excluir_publicacao: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const postId = String(formData.get('post_id') ?? '').trim();
		if (!UUID_PATTERN.test(postId)) {
			return fail(400, {
				socialAction: 'excluir_publicacao',
				postId,
				error: 'Publicação inválida.'
			});
		}
		try {
			const response = await backendFetch(
				`/api/v1/social/posts/${postId}`,
				locals.token,
				{ method: 'DELETE' }
			);
			if (!response.ok) {
				return fail(response.status, {
					socialAction: 'excluir_publicacao',
					postId,
					error: await backendError(
						response,
						'Não foi possível excluir a publicação agora.'
					)
				});
			}
			return {
				socialAction: 'excluir_publicacao',
				success: true,
				postId,
				message: 'Publicação excluída.'
			};
		} catch {
			return fail(503, {
				socialAction: 'excluir_publicacao',
				postId,
				error: 'Serviço indisponível ao excluir a publicação. Tente novamente.'
			});
		}
	},

	curtir: async ({ request, locals }) => handlePostLike(locals, request, true),
	descurtir: async ({ request, locals }) => handlePostLike(locals, request, false),
	salvar: async ({ request, locals }) => handlePostSave(locals, request, true),
	remover_salvo: async ({ request, locals }) => handlePostSave(locals, request, false),

	comentar: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const postId = String(formData.get('post_id') ?? '').trim();
		if (!UUID_PATTERN.test(postId)) {
			return fail(400, {
				socialAction: 'comentar',
				postId,
				error: 'Publicação inválida.'
			});
		}
		const validation = validateCommentContent(String(formData.get('content') ?? ''));
		if (!validation.ok) {
			return fail(400, {
				socialAction: 'comentar',
				postId,
				error: validation.error
			});
		}

		const rawParentId = String(formData.get('parent_id') ?? '').trim();
		let parentId: string | null = null;
		if (rawParentId.length > 0) {
			if (!UUID_PATTERN.test(rawParentId)) {
				return fail(400, {
					socialAction: 'comentar',
					postId,
					error: 'Comentário pai inválido.'
				});
			}
			parentId = rawParentId;
		}

		try {
			const response = await backendFetch(
				`/api/v1/social/posts/${postId}/comments`,
				locals.token,
				{
					method: 'POST',
					headers: { 'content-type': 'application/json' },
					body: JSON.stringify({ content: validation.value, parent_id: parentId })
				}
			);
			if (!response.ok) {
				return fail(response.status, {
					socialAction: 'comentar',
					postId,
					error: await backendError(
						response,
						'Não foi possível enviar o comentário agora.'
					)
				});
			}
			const comment = await response.json().catch(() => null);
			return { socialAction: 'comentar', success: true, postId, comment };
		} catch {
			return fail(503, {
				socialAction: 'comentar',
				postId,
				error: 'Serviço indisponível ao comentar. Tente novamente.'
			});
		}
	},

	excluir_comentario: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const commentId = String(formData.get('comment_id') ?? '').trim();
		const postId = String(formData.get('post_id') ?? '').trim();
		if (!UUID_PATTERN.test(commentId)) {
			return fail(400, {
				socialAction: 'excluir_comentario',
				postId,
				commentId,
				error: 'Comentário inválido.'
			});
		}
		try {
			const response = await backendFetch(
				`/api/v1/social/comments/${commentId}`,
				locals.token,
				{ method: 'DELETE' }
			);
			if (!response.ok) {
				return fail(response.status, {
					socialAction: 'excluir_comentario',
					postId,
					commentId,
					error: await backendError(
						response,
						'Não foi possível excluir o comentário agora.'
					)
				});
			}
			return {
				socialAction: 'excluir_comentario',
				success: true,
				postId,
				commentId
			};
		} catch {
			return fail(503, {
				socialAction: 'excluir_comentario',
				postId,
				commentId,
				error: 'Serviço indisponível ao excluir o comentário. Tente novamente.'
			});
		}
	}
};
