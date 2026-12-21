import { describe, expect, test } from 'bun:test';
import {
	estadoProjetoLabel,
	mapPerfilPresenceState,
	parsePerfilAba,
	parsePerfilPublico,
	perfilAtividadeHref,
	perfilAtividadeResumo,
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
