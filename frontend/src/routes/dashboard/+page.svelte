<script lang="ts">
	import BadgeMedal from '#lib/components/organisms/BadgeMedal/BadgeMedal.svelte';
	import WeeklyHoursChart from '#lib/components/organisms/WeeklyHoursChart/WeeklyHoursChart.svelte';
	import { formatBadgeDate, type BadgeTier } from '#lib/badges.ts';
	import { formatHours } from '#lib/hours.ts';
	import {
		formatActivityDate,
		isNewUserDashboard,
		type RecentActivityKind
	} from '#lib/dashboard.ts';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const ACTIVITY_LABELS: Record<RecentActivityKind, string> = {
		task: 'Tarefa',
		badge: 'Conquista',
		publication: 'Publicação'
	};
	const ACTIVITY_GLYPHS: Record<RecentActivityKind, string> = {
		task: '✓',
		badge: '★',
		publication: '✎'
	};
	const TIER_LABELS: Record<BadgeTier, string> = {
		common: 'Comum',
		rare: 'Rara',
		legendary: 'Lendária'
	};

	let dashboard = $derived(data.dashboard);
	let summary = $derived(dashboard?.summary ?? null);
	let novo = $derived(dashboard ? isNewUserDashboard(dashboard) : false);
	let weeklyTotal = $derived(
		dashboard?.weekly_activity.reduce((total, point) => total + point.duration_seconds, 0) ?? 0
	);
	let indicadores = $derived(
		summary
			? [
					{ rotulo: 'Horas na semana', valor: formatHours(summary.hours_week_seconds) },
					{ rotulo: 'Horas no total', valor: formatHours(summary.hours_total_seconds) },
					{ rotulo: 'Projetos ativos', valor: String(summary.active_projects) },
					{ rotulo: 'Projetos concluídos', valor: String(summary.completed_projects) },
					{ rotulo: 'Tarefas concluídas', valor: String(summary.completed_tasks) },
					{ rotulo: 'Tarefas na semana', valor: String(summary.completed_tasks_week) },
					{ rotulo: 'Conquistas', valor: String(summary.badges_earned) },
					{ rotulo: 'Conquistas no mês', valor: String(summary.badges_month) },
					{
						rotulo: 'Progresso médio',
						valor: `${summary.average_progress_percent}%`,
						progresso: summary.average_progress_percent
					}
				]
			: []
	);
</script>

<svelte:head>
	<title>Dashboard | UniLaunch</title>
	<meta
		name="description"
		content="Seus indicadores, horas da semana, atividades recentes e últimas conquistas."
	/>
</svelte:head>

<main class="dashboard-page">
	<header class="page-head">
		<h1>Dashboard</h1>
		<p class="subtitle">Seu dia a dia em um só lugar: horas, projetos, tarefas e conquistas.</p>
	</header>

	{#if data.unavailable || !dashboard || !summary}
		<section class="notice state" role="alert" aria-labelledby="indisponivel-title">
			<h2 id="indisponivel-title">Não foi possível carregar o Dashboard</h2>
			<p>O serviço de indicadores está indisponível no momento. Tente novamente.</p>
			<form method="POST" action="?/retry">
				<button class="primary" type="submit">Tentar novamente</button>
			</form>
		</section>
	{:else}
		{#if novo}
			<section class="notice welcome" role="status" aria-labelledby="boas-vindas-title">
				<h2 id="boas-vindas-title">Seu Dashboard está pronto para começar</h2>
				<p>
					Os indicadores aparecem conforme você trabalha. Entre em um projeto no Kanban,
					conclua tarefas e registre horas pelo Platform Companion para ver seus números
					crescerem aqui.
				</p>
				<div class="welcome-actions">
					<a class="primary" href="/">Ir para o Kanban</a>
					<a class="secondary" href="/conquistas">Ver conquistas</a>
				</div>
			</section>
		{/if}

		<section class="kpis" aria-label="Seus indicadores">
			<dl>
				{#each indicadores as indicador (indicador.rotulo)}
					<div class="indicator">
						<dt>{indicador.rotulo}</dt>
						<dd>{indicador.valor}</dd>
						{#if indicador.progresso !== undefined}
							<progress
								class="indicator-progress"
								value={indicador.progresso}
								max="100"
								aria-label="Progresso médio dos projetos ativos"
							></progress>
						{/if}
					</div>
				{/each}
			</dl>
		</section>

		<section class="section" aria-labelledby="grafico-title">
			<header class="section-head">
				<h2 id="grafico-title">Horas na semana</h2>
				<span class="section-meta">{formatHours(weeklyTotal)}</span>
			</header>
			{#if dashboard.weekly_activity.length > 0}
				<WeeklyHoursChart points={dashboard.weekly_activity} />
			{:else}
				<p class="empty-note">Ainda não há horas registradas nesta semana.</p>
			{/if}
		</section>

		<div class="lower">
			<section class="section" aria-labelledby="atividade-title">
				<header class="section-head">
					<h2 id="atividade-title">Atividade recente</h2>
				</header>
				{#if dashboard.recent_activity.length > 0}
					<ol class="timeline">
						{#each dashboard.recent_activity as activity, index (`${activity.kind}-${activity.occurred_at}-${index}`)}
							<li class="activity">
								<span class="activity-glyph" aria-hidden="true">
									{ACTIVITY_GLYPHS[activity.kind]}
								</span>
								<div class="activity-copy">
									<p>
										<span class="activity-kind">{ACTIVITY_LABELS[activity.kind]}</span>
										{activity.description}
									</p>
									<div class="activity-meta">
										{#if activity.board_title}<span>{activity.board_title}</span>{/if}
										<time datetime={activity.occurred_at}>
											{formatActivityDate(activity.occurred_at)}
										</time>
									</div>
								</div>
							</li>
						{/each}
					</ol>
				{:else}
					<p class="empty-note">
						Nenhuma atividade por aqui ainda. Conclua uma tarefa ou publique na Comunidade
						para começar seu histórico.
					</p>
				{/if}
			</section>

			<section class="section badges-section" aria-labelledby="conquistas-title">
				<header class="section-head">
					<h2 id="conquistas-title">Últimas conquistas</h2>
				</header>
				{#if dashboard.recent_badges.length > 0}
					<ul class="badge-list">
						{#each dashboard.recent_badges as badge (badge.badge_id)}
							<li class="badge-row">
								<BadgeMedal tier={badge.tier} size="small" />
								<div class="badge-copy">
									<h3>{badge.name}</h3>
									<p>
										{TIER_LABELS[badge.tier]} ·
										{badge.board_id ? 'Conquista de projeto' : 'Conquista global'}
									</p>
									<time datetime={badge.awarded_at}>{formatBadgeDate(badge.awarded_at)}</time>
								</div>
							</li>
						{/each}
					</ul>
				{:else}
					<p class="empty-note">Nenhuma conquista ainda. Continue evoluindo para desbloquear.</p>
				{/if}
			</section>
		</div>
	{/if}
</main>

<style>
	.dashboard-page {
		min-height: calc(100vh - 4rem);
		box-sizing: border-box;
		padding: 2.75rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.page-head {
		max-width: 78rem;
		margin: 0 auto;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border);
	}

	h1,
	h2,
	h3,
	p {
		margin: 0;
	}

	h1 {
		font: 700 clamp(2rem, 4vw, 2.75rem) var(--app-font-display);
		letter-spacing: -0.045em;
		line-height: 1.05;
	}

	h2 {
		font: 700 1.1rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	h3 {
		font: 650 0.92rem var(--app-font-display);
	}

	.subtitle {
		max-width: 42rem;
		margin-top: 0.5rem;
		color: var(--muted-foreground);
		font-size: 0.92rem;
		line-height: 1.55;
	}

	.kpis {
		max-width: 78rem;
		margin: 0 auto;
		border-bottom: 1px solid var(--border);
		padding: 1.1rem 0;
	}

	.kpis dl {
		display: grid;
		grid-template-columns: repeat(9, minmax(0, 1fr));
		margin: 0;
	}

	.indicator {
		display: grid;
		align-content: start;
		gap: 0.3rem;
		min-width: 0;
		border-left: 1px solid var(--border);
		padding: 0 0.9rem;
	}

	.indicator:first-child {
		border-left: 0;
		padding-left: 0;
	}

	.indicator dt {
		min-height: 1.9em;
		color: var(--muted-foreground);
		font-size: 0.71rem;
		font-weight: 500;
		line-height: 1.3;
	}

	.indicator dd {
		margin: 0;
		color: var(--foreground);
		font: 700 1.45rem var(--app-font-display);
		letter-spacing: -0.03em;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}

	.indicator-progress {
		display: block;
		width: 100%;
		height: 0.3rem;
		appearance: none;
		border: 0;
		margin-top: 0.25rem;
		overflow: hidden;
		border-radius: 1rem;
		background: var(--surface-soft);
	}

	.indicator-progress::-webkit-progress-bar {
		background: var(--surface-soft);
	}

	.indicator-progress::-webkit-progress-value {
		background: var(--primary);
	}

	.indicator-progress::-moz-progress-bar {
		background: var(--primary);
	}

	.section {
		max-width: 78rem;
		margin: 2rem auto 0;
		border-top: 1px solid var(--border);
		padding-top: 1.4rem;
	}

	.section-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.25rem;
	}

	.section-meta {
		color: var(--muted-foreground);
		font: 600 0.82rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.lower {
		display: grid;
		grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
		gap: 0 3rem;
		max-width: 78rem;
		margin: 0 auto;
	}

	.lower .section {
		max-width: none;
	}

	.timeline {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.activity {
		display: grid;
		grid-template-columns: 1.4rem minmax(0, 1fr);
		gap: 0.7rem;
		border-bottom: 1px solid var(--border);
		padding: 0.8rem 0;
	}

	.activity:last-child {
		border-bottom: 0;
	}

	.activity-glyph {
		display: grid;
		place-items: center;
		width: 1.3rem;
		height: 1.3rem;
		border-radius: 50%;
		background: var(--surface-soft);
		color: var(--primary-text);
		font-size: 0.65rem;
	}

	.activity-copy {
		min-width: 0;
	}

	.activity-copy p {
		color: var(--foreground);
		font-size: 0.88rem;
		line-height: 1.45;
	}

	.activity-kind {
		margin-right: 0.35rem;
		color: var(--muted-foreground);
		font-size: 0.72rem;
		font-weight: 600;
	}

	.activity-kind::after {
		content: "·";
		margin-left: 0.35rem;
	}

	.activity-meta {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		margin-top: 0.3rem;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.activity-meta > * + *::before {
		content: "·";
		margin-right: 0.5rem;
	}

	.badge-list {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.badge-row {
		display: flex;
		align-items: center;
		gap: 0.9rem;
		border-bottom: 1px solid var(--border);
		padding: 0.75rem 0;
	}

	.badge-row:last-child {
		border-bottom: 0;
	}

	.badge-copy {
		min-width: 0;
	}

	.badge-copy h3 {
		margin-bottom: 0.15rem;
	}

	.badge-copy p,
	.badge-copy time {
		color: var(--muted-foreground);
		font-size: 0.73rem;
		line-height: 1.4;
	}

	.badge-copy time {
		display: block;
		margin-top: 0.15rem;
	}

	.notice {
		max-width: 78rem;
		box-sizing: border-box;
		margin: 2rem auto 0;
		border-left: 2px solid var(--primary);
		padding: 1rem 1.25rem;
		background: var(--surface-soft);
	}

	.notice h2 {
		font-size: 1.05rem;
	}

	.notice p {
		max-width: 48rem;
		margin-top: 0.35rem;
		color: var(--muted-foreground);
		font-size: 0.88rem;
		line-height: 1.55;
	}

	.welcome-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		margin-top: 1rem;
	}

	.state {
		border-left-color: var(--destructive);
	}

	.state h2 {
		color: var(--destructive);
	}

	.state form {
		margin-top: 1rem;
	}

	.primary,
	.secondary {
		display: inline-block;
		border-radius: 0.4rem;
		padding: 0.6rem 0.95rem;
		cursor: pointer;
		font: 600 0.82rem var(--app-font-body);
		text-decoration: none;
	}

	.primary {
		border: 0;
		background: var(--primary);
		color: var(--primary-foreground);
	}

	.secondary {
		border: 1px solid var(--border);
		background: transparent;
		color: var(--foreground);
	}

	.primary:hover {
		background: color-mix(in srgb, var(--primary) 88%, #000);
	}

	.secondary:hover {
		border-color: var(--primary);
	}

	.empty-note {
		color: var(--muted-foreground);
		font-size: 0.85rem;
		line-height: 1.55;
	}

	@media (max-width: 1000px) {
		.kpis dl {
			grid-template-columns: repeat(3, minmax(0, 1fr));
			gap: 1.1rem 0;
		}

		.indicator:nth-child(4n + 1) {
			border-left: 0;
			padding-left: 0;
		}
	}

	@media (max-width: 900px) {
		.lower {
			grid-template-columns: minmax(0, 1fr);
		}

		.lower .section + .section {
			margin-top: 0;
		}
	}

	@media (max-width: 560px) {
		.kpis dl {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.indicator:nth-child(4n + 1) {
			border-left: 1px solid var(--border);
			padding-left: 0.9rem;
		}

		.indicator:nth-child(odd) {
			border-left: 0;
			padding-left: 0;
		}
	}
</style>
