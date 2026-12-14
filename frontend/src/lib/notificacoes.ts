import { asCount, asRecord } from './json.ts';
import { parseImagemDePerfil, type ImagemDePerfil } from './perfil.ts';

export type NotificacaoTipo =
	| 'badge'
	| 'comment'
	| 'reply'
	| 'like'
	| 'task_assigned'
	| 'task_completed'
	| 'task_comment'
	| 'task_reply'
	| 'task_mention';

export type NotificacaoActor = {
	id: string;
	nome: string;
	email: string;
	imagem: ImagemDePerfil | null;
};

export type Notificacao = {
	id: string;
	type: NotificacaoTipo;
	description: string;
	actor: NotificacaoActor | null;
	count: number;
	path: string;
	is_read: boolean;
	created_at: string;
	read_at: string | null;
};

export type NotificacaoPage = {
	items: Notificacao[];
	next_cursor: string | null;
	has_more: boolean;
};

const NOTIFICACAO_TIPOS: readonly NotificacaoTipo[] = [
	'badge',
	'comment',
	'reply',
	'like',
	'task_assigned',
	'task_completed',
	'task_comment',
	'task_reply',
	'task_mention'
];

const CAMINHO_POR_TIPO: Record<NotificacaoTipo, string> = {
	badge: '/conquistas',
	comment: '/comunidade',
	reply: '/comunidade',
	like: '/comunidade',
	task_assigned: '/',
	task_completed: '/',
	task_comment: '/',
	task_reply: '/',
	task_mention: '/'
};

const ROTULO_POR_CAMINHO: Record<string, string> = {
	'/comunidade': 'Abrir Comunidade',
	'/conquistas': 'Abrir Conquistas',
	'/': 'Abrir Kanban'
};

function parseTipo(value: unknown): NotificacaoTipo | null {
	return NOTIFICACAO_TIPOS.includes(value as NotificacaoTipo) ? (value as NotificacaoTipo) : null;
}

function parseActor(value: unknown): NotificacaoActor | null {
	const actor = asRecord(value);
	if (!actor || typeof actor.id !== 'string') return null;
	return {
		id: actor.id,
		nome: typeof actor.nome === 'string' ? actor.nome : '',
		email: typeof actor.email === 'string' ? actor.email : '',
		imagem: parseImagemDePerfil(actor.imagem)
	};
}

export function parseNotificacao(value: unknown): Notificacao | null {
	const item = asRecord(value);
	if (
		!item ||
		typeof item.id !== 'string' ||
		typeof item.description !== 'string' ||
		typeof item.created_at !== 'string'
	) {
		return null;
	}

	const tipo = parseTipo(item.type);
	if (!tipo) return null;

	const caminho = typeof item.path === 'string' && item.path.trim() ? item.path : CAMINHO_POR_TIPO[tipo];

	return {
		id: item.id,
		type: tipo,
		description: item.description,
		actor: parseActor(item.actor),
		count: asCount(item.count),
		path: caminho,
		is_read: item.is_read === true,
		created_at: item.created_at,
		read_at: typeof item.read_at === 'string' ? item.read_at : null
	};
}

export function parseNotificacaoPage(value: unknown): NotificacaoPage | null {
	const page = asRecord(value);
	if (!page || !Array.isArray(page.items)) return null;

	const nextCursor =
		typeof page.next_cursor === 'string' && page.next_cursor.trim() ? page.next_cursor : null;

	return {
		items: page.items.flatMap((item) => {
			const notificacao = parseNotificacao(item);
			return notificacao ? [notificacao] : [];
		}),
		next_cursor: nextCursor,
		has_more: page.has_more === true && nextCursor !== null
	};
}

export function parseNotificacaoContagem(value: unknown): number | null {
	const contagem = asRecord(value);
	if (!contagem) return null;
	if (typeof contagem.unread !== 'number' || !Number.isFinite(contagem.unread)) return null;
	if (contagem.unread < 0) return null;
	return Math.trunc(contagem.unread);
}

function splitNotificationPath(path: string): { pathname: string; params: URLSearchParams } {
	const [semHash] = path.split('#', 1);
	const [pathname, search = ''] = semHash.split('?', 2);
	return { pathname: pathname || '/', params: new URLSearchParams(search) };
}

export function notificationPathLabel(path: string): string {
	const { pathname, params } = splitNotificationPath(path);
	if (pathname === '/' && params.get('task')) return 'Abrir tarefa no Kanban';
	return ROTULO_POR_CAMINHO[pathname] ?? 'Abrir módulo relacionado';
}

export function notificationBellLabel(unread: number | null): string {
	if (unread === null) return 'Notificações';
	if (unread === 0) return 'Notificações, nenhuma não lida';
	return `Notificações, ${unread} ${unread === 1 ? 'não lida' : 'não lidas'}`;
}

export function markNotificationRead(
	items: Notificacao[],
	id: string,
	readAt: string
): Notificacao[] {
	return items.map((item) => {
		if (item.id !== id || item.is_read) return item;
		return { ...item, is_read: true, read_at: readAt };
	});
}

export function markAllNotificationsRead(items: Notificacao[], readAt: string): Notificacao[] {
	return items.map((item) =>
		item.is_read ? item : { ...item, is_read: true, read_at: readAt }
	);
}
