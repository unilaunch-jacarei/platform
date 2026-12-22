/**
 * Parser, tipos e helpers de visualização para o Currículo Vivo público
 * (`/perfil` e `/pessoas/[id]`), consumindo `GET /api/v1/usuarios/{id}/perfil`.
 */

import {
	isBadgeRaridade,
	MAX_PINNED_BADGES,
	type BadgeRaridade
} from '#lib/badges.ts';
import {
	parseCosmeticosEquipados,
	type CosmeticosEquipados
} from '#lib/cosmeticos.ts';
import { parsePapelConta, type PapelConta } from '#lib/papel-conta.ts';
import type { PresenceState } from '#lib/presenca.ts';

export type PerfilAba = 'visao-geral' | 'atividade' | 'conexoes';

export const PERFIL_ABAS: { key: PerfilAba; label: string }[] = [
	{ key: 'visao-geral', label: 'Visão geral' },
	{ key: 'atividade', label: 'Atividade' },
	{ key: 'conexoes', label: 'Conexões' }
];

export type PerfilPresenca = {
	estado: 'online' | 'focado' | 'invisivel' | 'offline';
	atividade: string | null;
	projetoId: string | null;
	ativo: boolean;
};

export type PerfilContadores = {
	seguindo: number;
	seguidores: number;
	projetos: number;
	entregasConcluidas: number;
};

export type PerfilVinculo = {
	seguindo: boolean;
	meSegue: boolean;
	colegas: boolean;
};

export type PerfilProjeto = {
	id: string;
	title: string;
	description: string | null;
	role: string;
	state: string;
	progress: number;
	taskCount: number;
	doneCount: number;
	isLancado: boolean;
};

export type PerfilBadge = {
	id: string;
	badgeId: string;
	name: string;
	description: string | null;
	icon: string | null;
	imageUrl: string | null;
	grantType: string;
	raridade: BadgeRaridade;
	awardedAt: string;
	justification: string | null;
	isPinned: boolean;
};

export type PerfilResumoTempo = {
	pontoSeconds: number;
	companionSeconds: number;
};

export type PerfilAtividadeItem = {
	id: string;
	source: 'projeto' | 'ponto' | 'companion';
	action: string;
	boardId: string | null;
	boardTitle: string | null;
	taskId: string | null;
	taskTitle: string | null;
	detail: string | null;
	durationSeconds: number | null;
	createdAt: string;
};

export type PerfilPublico = {
	id: string;
	nome: string;
	papelConta: PapelConta;
	createdAt: string | null;
	presenca: PerfilPresenca;
	contadores: PerfilContadores;
	vinculo: PerfilVinculo;
	projetos: PerfilProjeto[];
	badges: PerfilBadge[];
	badgesDestaque: PerfilBadge[];
	cosmeticosEquipados: CosmeticosEquipados;
	resumoTempo: PerfilResumoTempo;
	atividadeRecente: PerfilAtividadeItem[];
};

function asRecord(value: unknown): Record<string, unknown> | null {
	return value && typeof value === 'object' ? (value as Record<string, unknown>) : null;
}

function asNonNegativeInt(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}

export function parsePerfilAba(raw: string | null | undefined): PerfilAba {
	if (raw === 'atividade' || raw === 'conexoes') return raw;
	return 'visao-geral';
}

export function mapPerfilPresenceState(presenca: PerfilPresenca): PresenceState {
	if (!presenca.ativo || presenca.estado === 'offline') return 'offline';
	if (presenca.estado === 'focado') return 'focused';
	if (presenca.estado === 'invisivel') return 'invisible';
	return 'online';
}

export function estadoProjetoLabel(state: string): string {
	if (state === 'contratando') return 'Contratando';
	if (state === 'concluido') return 'Concluído';
	return 'Em andamento';
}

export function estadoProjetoTone(state: string): 'info' | 'brand' | 'success' {
	if (state === 'contratando') return 'info';
	if (state === 'concluido') return 'success';
	return 'brand';
}

export function roleProjetoLabel(role: string): string {
	if (role === 'owner') return 'Criador';
	if (role === 'admin') return 'Administrador';
	if (role === 'viewer') return 'Cliente';
	return 'Membro';
}

export function perfilAtividadeHref(item: PerfilAtividadeItem): string | null {
	if (!item.boardId) return null;
	if (item.taskId) return `/projetos/${item.boardId}/quadro?tarefa=${encodeURIComponent(item.taskId)}`;
	return `/projetos/${item.boardId}/quadro`;
}

export function perfilAtividadeResumo(item: PerfilAtividadeItem): string {
	if (item.source === 'ponto') return 'Registrou tempo no Ponto';
	if (item.source === 'companion') {
		return item.taskTitle ? `Trabalhou no Companion em “${item.taskTitle}”` : 'Registrou tempo no Companion';
	}
	const action = item.action.toLowerCase();
	const target = item.taskTitle ? `“${item.taskTitle}”` : 'uma tarefa';
	if (action === 'created' || action === 'create') return `Criou ${target}`;
	if (action === 'moved' || action === 'move') return `Moveu ${target}`;
	if (action === 'completed' || action === 'done') return `Concluiu ${target}`;
	if (action === 'deleted' || action === 'delete') return `Removeu ${target}`;
	return `Atualizou ${target}`;
}

export function splitProjetosLancados(projetos: PerfilProjeto[]): {
	lancados: PerfilProjeto[];
	outros: PerfilProjeto[];
} {
	const lancados: PerfilProjeto[] = [];
	const outros: PerfilProjeto[] = [];
	for (const projeto of projetos) {
		if (projeto.isLancado) lancados.push(projeto);
		else outros.push(projeto);
	}
	return { lancados, outros };
}

export function parsePerfilPresenca(raw: unknown): PerfilPresenca {
	const rec = asRecord(raw);
	const estadoRaw = rec?.estado;
	const estado =
		estadoRaw === 'online' || estadoRaw === 'focado' || estadoRaw === 'invisivel' || estadoRaw === 'offline'
			? estadoRaw
			: 'offline';
	return {
		estado,
		atividade: typeof rec?.atividade === 'string' && rec.atividade.trim() ? rec.atividade.trim() : null,
		projetoId: typeof rec?.projeto_id === 'string' ? rec.projeto_id : null,
		ativo: rec?.ativo === true
	};
}

function parseProjeto(raw: unknown): PerfilProjeto | null {
	const rec = asRecord(raw);
	if (!rec || typeof rec.id !== 'string' || typeof rec.title !== 'string') return null;
	const progress = Math.min(100, asNonNegativeInt(rec.progress));
	return {
		id: rec.id,
		title: rec.title,
		description: typeof rec.description === 'string' && rec.description.trim() ? rec.description.trim() : null,
		role: typeof rec.role === 'string' ? rec.role : 'member',
		state: typeof rec.state === 'string' ? rec.state : 'em_andamento',
		progress,
		taskCount: asNonNegativeInt(rec.task_count),
		doneCount: asNonNegativeInt(rec.done_count),
		isLancado: rec.is_lancado === true
	};
}

function parseBadge(raw: unknown): PerfilBadge | null {
	const rec = asRecord(raw);
	const badge = asRecord(rec?.badge);
	if (!rec || typeof rec.id !== 'string' || !badge || typeof badge.name !== 'string') return null;
	return {
		id: rec.id,
		badgeId: typeof rec.badge_id === 'string' ? rec.badge_id : String(badge.id ?? ''),
		name: badge.name,
		description: typeof badge.description === 'string' && badge.description.trim() ? badge.description.trim() : null,
		icon: typeof badge.icon === 'string' && badge.icon.trim() ? badge.icon.trim() : null,
		imageUrl: typeof badge.image_url === 'string' && badge.image_url.trim() ? badge.image_url.trim() : null,
		grantType: typeof badge.grant_type === 'string' ? badge.grant_type : 'merit',
		raridade: isBadgeRaridade(badge.raridade) ? badge.raridade : 'comum',
		awardedAt: typeof rec.awarded_at === 'string' ? rec.awarded_at : '',
		justification: typeof rec.justification === 'string' && rec.justification.trim() ? rec.justification.trim() : null,
		isPinned: rec.is_pinned === true
	};
}

export function selectPinnedBadges(
	badges: PerfilBadge[],
	limit: number = MAX_PINNED_BADGES
): PerfilBadge[] {
	const safeLimit = Number.isFinite(limit) ? Math.max(0, Math.floor(limit)) : MAX_PINNED_BADGES;
	return badges.filter((badge) => badge.isPinned).slice(0, safeLimit);
}

function parseAtividadeItem(raw: unknown): PerfilAtividadeItem | null {
	const rec = asRecord(raw);
	if (!rec || typeof rec.id !== 'string' || typeof rec.created_at !== 'string') return null;
	const source =
		rec.source === 'projeto' || rec.source === 'ponto' || rec.source === 'companion'
			? rec.source
			: 'projeto';
	return {
		id: rec.id,
		source,
		action: typeof rec.action === 'string' ? rec.action : 'update',
		boardId: typeof rec.board_id === 'string' ? rec.board_id : null,
		boardTitle: typeof rec.board_title === 'string' ? rec.board_title : null,
		taskId: typeof rec.task_id === 'string' ? rec.task_id : null,
		taskTitle: typeof rec.task_title === 'string' ? rec.task_title : null,
		detail: typeof rec.detail === 'string' && rec.detail.trim() ? rec.detail.trim() : null,
		durationSeconds: typeof rec.duration_seconds === 'number' && Number.isFinite(rec.duration_seconds) ? Math.max(0, Math.floor(rec.duration_seconds)) : null,
		createdAt: rec.created_at
	};
}

export function parsePerfilPublico(payload: unknown): PerfilPublico | null {
	const rec = asRecord(payload);
	if (!rec || typeof rec.id !== 'string') return null;
	const contadores = asRecord(rec.contadores);
	const vinculo = asRecord(rec.vinculo);
	const resumoTempo = asRecord(rec.resumo_tempo);
	const badges = Array.isArray(rec.badges)
		? rec.badges.map(parseBadge).filter((b): b is PerfilBadge => b !== null)
		: [];
	const badgesDestaque = Array.isArray(rec.badges_destaque)
		? rec.badges_destaque
				.map(parseBadge)
				.filter((b): b is PerfilBadge => b !== null)
				.slice(0, MAX_PINNED_BADGES)
		: selectPinnedBadges(badges);
	return {
		id: rec.id,
		nome: typeof rec.nome === 'string' ? rec.nome : '',
		papelConta: parsePapelConta(rec.papel_conta),
		createdAt: typeof rec.created_at === 'string' ? rec.created_at : null,
		presenca: parsePerfilPresenca(rec.presenca),
		contadores: {
			seguindo: asNonNegativeInt(contadores?.seguindo),
			seguidores: asNonNegativeInt(contadores?.seguidores),
			projetos: asNonNegativeInt(contadores?.projetos),
			entregasConcluidas: asNonNegativeInt(contadores?.entregas_concluidas)
		},
		vinculo: {
			seguindo: vinculo?.seguindo === true,
			meSegue: vinculo?.me_segue === true,
			colegas: vinculo?.colegas === true
		},
		projetos: Array.isArray(rec.projetos)
			? rec.projetos.map(parseProjeto).filter((p): p is PerfilProjeto => p !== null)
			: [],
		badges,
		badgesDestaque,
		cosmeticosEquipados: parseCosmeticosEquipados(rec.cosmeticos_equipados),
		resumoTempo: {
			pontoSeconds: asNonNegativeInt(resumoTempo?.ponto_seconds),
			companionSeconds: asNonNegativeInt(resumoTempo?.companion_seconds)
		},
		atividadeRecente: Array.isArray(rec.atividade_recente)
			? rec.atividade_recente
					.map(parseAtividadeItem)
					.filter((item): item is PerfilAtividadeItem => item !== null)
			: []
	};
}
