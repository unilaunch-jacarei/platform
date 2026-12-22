import { describe, expect, test } from 'bun:test';
import {
	estadoProjetoLabel,
	mapPerfilPresenceState,
	parsePerfilAba,
	parsePerfilPublico,
	perfilAtividadeHref,
	perfilAtividadeResumo,
	selectPinnedBadges,
	splitProjetosLancados
} from './perfil.ts';

describe('perfil helpers', () => {
	test('parsePerfilAba cai em visao-geral para valores desconhecidos', () => {
		expect(parsePerfilAba(null)).toBe('visao-geral');
		expect(parsePerfilAba('invalida')).toBe('visao-geral');
		expect(parsePerfilAba('atividade')).toBe('atividade');
		expect(parsePerfilAba('conexoes')).toBe('conexoes');
	});

	test('mapPerfilPresenceState respeita ativo e focado', () => {
		expect(
			mapPerfilPresenceState({ estado: 'online', atividade: null, projetoId: null, ativo: false })
		).toBe('offline');
		expect(
			mapPerfilPresenceState({ estado: 'focado', atividade: 'No Ponto', projetoId: 'b1', ativo: true })
		).toBe('focused');
		expect(
			mapPerfilPresenceState({ estado: 'online', atividade: null, projetoId: null, ativo: true })
		).toBe('online');
	});

	test('parsePerfilPublico normaliza payload e mantém Ponto e Companion separados', () => {
		const parsed = parsePerfilPublico({
			id: 'u1',
			nome: 'Ana',
			papel_conta: 'gerente',
			presenca: { estado: 'online', atividade: 'No Quadro', projeto_id: 'b1', ativo: true },
			contadores: { seguindo: 2, seguidores: 5, projetos: 1, entregas_concluidas: 3 },
			vinculo: { seguindo: true, me_segue: false, colegas: true },
			projetos: [
				{
					id: 'b1',
					title: 'Portal ONG',
					description: 'Site',
					role: 'owner',
					state: 'contratando',
					progress: 50,
					task_count: 4,
					done_count: 2,
					is_lancado: true
				}
			],
			badges: [
				{
					id: 'ub1',
					badge_id: 'badge-1',
					awarded_at: '2026-12-01T10:00:00Z',
					justification: 'Destaque',
					badge: { name: 'Pioneira', description: 'Primeiro projeto', icon: 'sparkles', grant_type: 'merit' }
				}
			],
			resumo_tempo: { ponto_seconds: 3600, companion_seconds: 1800 },
			atividade_recente: [
				{
					id: 'projeto:1',
					source: 'projeto',
					action: 'moved',
					board_id: 'b1',
					board_title: 'Portal ONG',
					task_id: 't1',
					task_title: 'Header',
					created_at: '2026-12-20T12:00:00Z'
				}
			]
		});

		expect(parsed).not.toBeNull();
		expect(parsed?.papelConta).toBe('gerente');
		expect(parsed?.resumoTempo).toEqual({ pontoSeconds: 3600, companionSeconds: 1800 });
		expect(parsed?.badges[0].name).toBe('Pioneira');
		expect(estadoProjetoLabel(parsed!.projetos[0].state)).toBe('Contratando');
		expect(perfilAtividadeHref(parsed!.atividadeRecente[0])).toBe('/projetos/b1/quadro?tarefa=t1');
		expect(perfilAtividadeResumo(parsed!.atividadeRecente[0])).toContain('Moveu');
	});

	test('parsePerfilPublico lê cosméticos equipados, badges fixadas e raridade', () => {
		const parsed = parsePerfilPublico({
			id: 'u1',
			nome: 'Ana',
			papel_conta: 'dev',
			badges: [
				{
					id: 'ub1',
					badge_id: 'b1',
					awarded_at: '2026-12-01T10:00:00Z',
					is_pinned: true,
					badge: { name: 'Pioneira', raridade: 'lendaria', grant_type: 'merit' }
				},
				{
					id: 'ub2',
					badge_id: 'b2',
					awarded_at: '2026-12-02T10:00:00Z',
					is_pinned: false,
					badge: { name: 'Maratonista', raridade: 'rara', grant_type: 'automatic' }
				}
			],
			badges_destaque: [
				{
					id: 'ub1',
					badge_id: 'b1',
					awarded_at: '2026-12-01T10:00:00Z',
					is_pinned: true,
					badge: { name: 'Pioneira', raridade: 'lendaria', grant_type: 'merit' }
				}
			],
			cosmeticos_equipados: {
				moldura: {
					id: 'c1',
					slug: 'neon-violeta',
					nome: 'Neon Violeta',
					raridade: 'comum',
					token_key: 'neon-violeta',
					categoria: 'moldura'
				},
				titulo: {
					id: 'c2',
					slug: 'mentor',
					nome: 'Mentor',
					raridade: 'lendaria',
					token_key: 'mentor',
					categoria: 'titulo'
				},
				capa: null,
				efeito: null
			}
		});

		expect(parsed).not.toBeNull();
		expect(parsed?.badges[0].raridade).toBe('lendaria');
		expect(parsed?.badges[0].isPinned).toBe(true);
		expect(parsed?.badges[1].isPinned).toBe(false);
		expect(parsed?.badgesDestaque).toHaveLength(1);
		expect(parsed?.badgesDestaque[0].name).toBe('Pioneira');
		expect(parsed?.cosmeticosEquipados.moldura?.tokenKey).toBe('neon-violeta');
		expect(parsed?.cosmeticosEquipados.titulo?.nome).toBe('Mentor');
		expect(parsed?.cosmeticosEquipados.capa).toBeUndefined();
	});

	test('parsePerfilPublico mantém compatibilidade quando cosméticos/destaques não vêm no payload', () => {
		const parsed = parsePerfilPublico({
			id: 'u1',
			nome: 'Ana',
			badges: [
				{
					id: 'ub1',
					badge_id: 'b1',
					awarded_at: '2026-12-01T10:00:00Z',
					badge: { name: 'Pioneira', grant_type: 'merit' }
				}
			]
		});

		expect(parsed).not.toBeNull();
		expect(parsed?.cosmeticosEquipados).toEqual({});
		expect(parsed?.badgesDestaque).toEqual([]);
		expect(parsed?.badges[0].raridade).toBe('comum');
		expect(parsed?.badges[0].isPinned).toBe(false);
	});

	test('selectPinnedBadges retorna no máximo 3 fixadas', () => {
		const badges = [1, 2, 3, 4].map((n) => ({
			id: `ub${n}`,
			badgeId: `b${n}`,
			name: `Badge ${n}`,
			description: null,
			icon: null,
			imageUrl: null,
			grantType: 'merit',
			raridade: 'comum' as const,
			awardedAt: '2026-12-01T10:00:00Z',
			justification: null,
			isPinned: true
		}));
		expect(selectPinnedBadges(badges)).toHaveLength(3);
		expect(selectPinnedBadges(badges).map((b) => b.id)).toEqual(['ub1', 'ub2', 'ub3']);
	});

	test('splitProjetosLancados separa projetos lançados de participações', () => {
		const { lancados, outros } = splitProjetosLancados([
			{
				id: '1',
				title: 'A',
				description: null,
				role: 'owner',
				state: 'contratando',
				progress: 10,
				taskCount: 1,
				doneCount: 0,
				isLancado: true
			},
			{
				id: '2',
				title: 'B',
				description: null,
				role: 'member',
				state: 'em_andamento',
				progress: 80,
				taskCount: 5,
				doneCount: 4,
				isLancado: false
			}
		]);
		expect(lancados.map((p) => p.id)).toEqual(['1']);
		expect(outros.map((p) => p.id)).toEqual(['2']);
	});
});
