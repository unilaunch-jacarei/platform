import { validatePostContent } from '#lib/social.ts';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';

type Draft = { content: string; boardId: string };
type PublishResult = { ok: true } | { ok: false; status: number; error: string; draft: Draft };

const ESCOLHA_PROJETO = 'Escolha outro Projeto ou publique para toda a comunidade.';

export async function publishPost(formData: FormData, token: string): Promise<PublishResult> {
	const content = String(formData.get('content') ?? '');
	const boardId = String(formData.get('board_id') ?? '').trim();
	const draft = { content, boardId };
	const validation = validatePostContent(content);
	if (!validation.ok) {
		return { ok: false, status: 400, error: validation.error, draft };
	}
	if (boardId && !UUID_PATTERN.test(boardId)) {
		return { ok: false, status: 400, error: `Projeto inválido. ${ESCOLHA_PROJETO}`, draft };
	}

	try {
		const response = await backendFetch('/api/v1/social/posts', token, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ content: validation.value, board_id: boardId || null })
		});
		if (!response.ok) {
			return {
				ok: false,
				status: response.status,
				error: await backendError(response, 'Não foi possível publicar agora.', {
					403: `Você precisa ser Membro do Projeto para publicar nele. ${ESCOLHA_PROJETO}`,
					404: `Projeto indisponível. ${ESCOLHA_PROJETO}`
				}),
				draft
			};
		}
		return { ok: true };
	} catch {
		return {
			ok: false,
			status: 503,
			error: 'Serviço indisponível ao publicar. Tente novamente.',
			draft
		};
	}
}
