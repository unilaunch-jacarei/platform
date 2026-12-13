import { backendFetch } from '#lib/server/backend.ts';
import {
	parseNotificacao,
	parseNotificacaoContagem,
	parseNotificacaoPage,
	type Notificacao,
	type NotificacaoPage
} from '#lib/notificacoes.ts';

export type NotificacaoQuery = {
	cursor?: string | null;
	limit?: number;
};

export type ResultadoMarcarLida = {
	ok: boolean;
	notificacao: Notificacao | null;
};

/** Busca uma página da lista de notificações e valida o contrato recebido. */
export async function fetchNotificacoes(
	token: string,
	query: NotificacaoQuery = {}
): Promise<NotificacaoPage | null> {
	const params = new URLSearchParams({ limit: String(query.limit ?? 20) });
	if (query.cursor) params.set('cursor', query.cursor);

	try {
		const response = await backendFetch(`/api/v1/notificacoes?${params.toString()}`, token);
		if (!response.ok) return null;
		return parseNotificacaoPage(await response.json());
	} catch {
		return null;
	}
}

/** Lê o total de não lidas visíveis para o contador da barra superior. */
export async function fetchNotificacaoContagem(token: string): Promise<number | null> {
	try {
		const response = await backendFetch('/api/v1/notificacoes/contagem', token);
		if (!response.ok) return null;
		return parseNotificacaoContagem(await response.json());
	} catch {
		return null;
	}
}

/** Marca uma notificação do destinatário como lida. */
export async function marcarNotificacaoLida(
	token: string,
	id: string
): Promise<ResultadoMarcarLida> {
	try {
		const response = await backendFetch(
			`/api/v1/notificacoes/${encodeURIComponent(id)}/lida`,
			token,
			{ method: 'PATCH' }
		);
		if (!response.ok) return { ok: false, notificacao: null };
		return { ok: true, notificacao: parseNotificacao(await response.json()) };
	} catch {
		return { ok: false, notificacao: null };
	}
}

/** Marca todas as notificações visíveis do destinatário como lidas. */
export async function marcarTodasNotificacoesLidas(token: string): Promise<boolean> {
	try {
		const response = await backendFetch('/api/v1/notificacoes/lidas', token, { method: 'POST' });
		return response.ok;
	} catch {
		return false;
	}
}
