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
</script>

<svelte:head>
	<title>Dashboard | UniLaunch</title>
	<meta
		name="description"
		content="Seus indicadores, horas da semana, atividades recentes e últimas conquistas."
	/>
</svelte:head>

<main class="dashboard-page">
	<header class="hero">
		<div>
			<p class="eyebrow">Visão geral</p>
			<h1>Dashboard</h1>
			<p class="subtitle">
				Seu dia a dia em um só lugar: horas, projetos, tarefas e conquistas.
			</p>
		</div>
	</header>

	{#if data.unavailable || !dashboard || !summary}
		<section class="state" role="alert" aria-labelledby="indisponivel-title">
			<h2 id="indisponivel-title">Não foi possível carregar o Dashboard</h2>
			<p>O serviço de indicadores está indisponível no momento. Tente novamente.</p>
			<form method="POST" action="?/retry">
				<button class="primary" type="submit">Tentar novamente</button>
			</form>
		</section>
	{:else}
		{#if novo}
			<section class="welcome" role="status" aria-labelledby="boas-vindas-title">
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

		<section class="panel" aria-labelledby="resumo-title">
			<header class="panel-heading">
				<div>
					<p class="eyebrow">Resumo</p>
					<h2 id="resumo-title">Seus indicadores</h2>
				</div>
			</header>
			<dl class="indicators">
				<div class="indicator">
					<dt>Horas na semana</dt>
					<dd>{formatHours(summary.hours_week_seconds)}</dd>
				</div>
				<div class="indicator">
					<dt>Horas no total</dt>
					<dd>{formatHours(summary.hours_total_seconds)}</dd>
				</div>
				<div class="indicator">
					<dt>Projetos ativos</dt>
					<dd>{summary.active_projects}</dd>
				</div>
				<div class="indicator">
					<dt>Projetos concluídos</dt>
					<dd>{summary.completed_projects}</dd>
				</div>
				<div class="indicator">
					<dt>Tarefas concluídas</dt>
					<dd>{summary.completed_tasks}</dd>
				</div>
				<div class="indicator">
					<dt>Tarefas na semana</dt>
					<dd>{summary.completed_tasks_week}</dd>
				</div>
				<div class="indicator">
					<dt>Conquistas</dt>
					<dd>{summary.badges_earned}</dd>
				</div>
				<div class="indicator">
					<dt>Conquistas no mês</dt>
					<dd>{summary.badges_month}</dd>
				</div>
				<div class="indicator">
					<dt>Progresso médio</dt>
					<dd>{summary.average_progress_percent}%</dd>
					<progress
						class="indicator-progress"
						value={summary.average_progress_percent}
						max="100"
						aria-label="Progresso médio dos projetos ativos"
					></progress>
				</div>
			</dl>
		</section>

		<div class="columns">
			<section class="panel" aria-labelledby="grafico-title">
				<header class="panel-heading">
					<div>
						<p class="eyebrow">Rotina</p>
						<h2 id="grafico-title">Horas na semana</h2>
					</div>
					<span class="panel-total">{formatHours(weeklyTotal)}</span>
				</header>
				{#if dashboard.weekly_activity.length > 0}
					<WeeklyHoursChart points={dashboard.weekly_activity} />
				{:else}
					<p class="empty-note">Ainda não há horas registradas nesta semana.</p>
				{/if}
			</section>

			<section class="panel" aria-labelledby="atividade-title">
				<header class="panel-heading">
					<div>
						<p class="eyebrow">Histórico</p>
						<h2 id="atividade-title">Atividade recente</h2>
					</div>
				</header>
				{#if dashboard.recent_activity.length > 0}
					<ol class="activity-list">
						{#each dashboard.recent_activity as activity, index (`${activity.kind}-${activity.occurred_at}-${index}`)}
							<li class="activity">
								<span class="activity-kind {activity.kind}">
									<span aria-hidden="true">{ACTIVITY_GLYPHS[activity.kind]}</span>
									{ACTIVITY_LABELS[activity.kind]}
								</span>
								<p>{activity.description}</p>
								<div class="activity-meta">
									{#if activity.board_title}<span>{activity.board_title}</span>{/if}
									<time datetime={activity.occurred_at}>
										{formatActivityDate(activity.occurred_at)}
									</time>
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
		</div>

		<section class="panel" aria-labelledby="conquistas-title">
			<header class="panel-heading">
				<div>
					<p class="eyebrow">Reconhecimento</p>
					<h2 id="conquistas-title">Últimas conquistas</h2>
				</div>
			</header>
			{#if dashboard.recent_badges.length > 0}
				<ul class="badge-list">
					{#each dashboard.recent_badges as badge (badge.badge_id)}
						<li class="badge-card">
							<BadgeMedal tier={badge.tier} size="small" />
							<div class="badge-copy">
								<span class="badge-tier">{TIER_LABELS[badge.tier]}</span>
								<h3>{badge.name}</h3>
								<p>{badge.board_id ? 'Conquista de projeto' : 'Conquista global'}</p>
								<time datetime={badge.awarded_at}>{formatBadgeDate(badge.awarded_at)}</time>
							</div>
						</li>
					{/each}
				</ul>
			{:else}
				<p class="empty-note">Nenhuma conquista ainda. Continue evoluindo para desbloquear.</p>
			{/if}
		</section>
	{/if}
</main>

<style>
	.dashboard-page {
		min-height: calc(100vh - 4.4rem);
		padding: 3rem clamp(1rem, 5vw, 5rem) 5rem;
		box-sizing: border-box;
		background:
			radial-gradient(circle at 20% 0, #182150 0, transparent 30%),
			var(--background, #080a18);
		color: var(--foreground, #edf0fa);
	}

	.hero {
		max-width: 78rem;
		margin: 0 auto 2rem;
		padding-bottom: 2.5rem;
		border-bottom: 1px solid #252b4e;
	}

	.eyebrow {
		margin: 0 0 0.45rem;
		color: #9880ff;
		font-size: 0.68rem;
		font-weight: 800;
		letter-spacing: 0.15em;
		text-transform: uppercase;
	}

	h1,
	h2,
	h3,
	p {
		margin: 0;
	}

	h1 {
		font: 800 clamp(2.2rem, 5vw, 4.3rem) var(--app-font-display);
		letter-spacing: -0.06em;
	}

	h2 {
		font: 750 1.55rem var(--app-font-display);
	}

	h3 {
		font: 750 1.05rem var(--app-font-display);
	}

	.subtitle {
		max-width: 42rem;
		margin-top: 0.6rem;
		color: #8e99b7;
		font-size: 0.9rem;
		line-height: 1.55;
	}

	.panel {
		max-width: 78rem;
		margin: 0 auto 2rem;
		border: 1px solid #262c4b;
		border-radius: 1rem;
		padding: 1.5rem;
		background: linear-gradient(145deg, #14182f, #0e1124);
	}

	.panel-heading {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.35rem;
	}

	.panel-heading h2 {
		margin-top: 0.25rem;
	}

	.panel-total {
		color: #a894ff;
		font: 800 0.95rem var(--app-font-display);
	}

	.indicators {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr));
		gap: 0.75rem;
		margin: 0;
	}

	.indicator {
		display: grid;
		gap: 0.3rem;
		border: 1px solid #262c4b;
		border-radius: 0.9rem;
		padding: 0.9rem 1rem;
		background: #10142b;
	}

	.indicator dt {
		color: #7d8ba8;
		font-size: 0.72rem;
		font-weight: 700;
	}

	.indicator dd {
		margin: 0;
		color: #edf0fa;
		font: 800 1.35rem var(--app-font-display);
		letter-spacing: -0.03em;
	}

	.indicator-progress {
		display: block;
		width: 100%;
		height: 0.35rem;
		appearance: none;
		border: 0;
		margin-top: 0.2rem;
		overflow: hidden;
		border-radius: 1rem;
		background: #252a43;
	}

	.indicator-progress::-webkit-progress-bar {
		background: #252a43;
	}

	.indicator-progress::-webkit-progress-value {
		background: #a587ff;
	}

	.indicator-progress::-moz-progress-bar {
		background: #a587ff;
	}

	.columns {
		display: grid;
		grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
		gap: 1rem;
		max-width: 78rem;
		margin: 0 auto;
	}

	.columns > .panel {
		max-width: none;
		margin: 0 0 1rem;
	}

	.activity-list {
		display: grid;
		gap: 0.65rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.activity {
		display: grid;
		gap: 0.35rem;
		border: 1px solid #262c4b;
		border-radius: 0.8rem;
		padding: 0.8rem 0.9rem;
		background: #10142b;
	}

	.activity p {
		color: #dfe4f3;
		font-size: 0.85rem;
		line-height: 1.45;
	}

	.activity-kind {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		width: fit-content;
		border-radius: 999px;
		padding: 0.18rem 0.55rem;
		background: #1a2142;
		color: #a9b5d1;
		font-size: 0.63rem;
		font-weight: 800;
		letter-spacing: 0.08em;
		text-transform: uppercase;
	}

	.activity-kind.task {
		background: #1c2b48;
		color: #a9d2ff;
	}

	.activity-kind.badge {
		background: #2a2449;
		color: #d2c0ff;
	}

	.activity-kind.publication {
		background: #1e3140;
		color: #a9e3e6;
	}

	.activity-meta {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 0.4rem;
		color: #68738e;
		font-size: 0.68rem;
	}

	.badge-list {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr));
		gap: 0.85rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.badge-card {
		display: flex;
		align-items: center;
		gap: 1rem;
		border: 1px solid #262c4b;
		border-radius: 0.9rem;
		padding: 1rem;
		background: linear-gradient(145deg, #14182f, #0e1124);
	}

	.badge-copy {
		min-width: 0;
	}

	.badge-copy h3 {
		margin: 0.3rem 0;
	}

	.badge-copy p {
		color: #8e99b7;
		font-size: 0.72rem;
	}

	.badge-copy time {
		display: block;
		margin-top: 0.5rem;
		color: #68738e;
		font-size: 0.68rem;
	}

	.badge-tier {
		color: #9880ff;
		font-size: 0.63rem;
		font-weight: 800;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}

	.welcome,
	.state {
		max-width: 78rem;
		box-sizing: border-box;
		margin: 0 auto 2rem;
		border: 1px solid #293052;
		border-radius: 0.9rem;
		padding: 1.4rem;
		background: #11152b;
	}

	.welcome h2,
	.state h2 {
		font-size: 1.1rem;
	}

	.welcome p,
	.state p {
		max-width: 46rem;
		margin-top: 0.4rem;
		color: #8490ad;
		font-size: 0.85rem;
		line-height: 1.55;
	}

	.welcome-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem;
		margin-top: 1rem;
	}

	.state {
		margin-top: 2rem;
		border-color: #713547;
	}

	.state h2 {
		color: #ff9cae;
	}

	.state form {
		margin-top: 1rem;
	}

	.primary,
	.secondary {
		display: inline-block;
		border-radius: 0.7rem;
		padding: 0.7rem 1rem;
		cursor: pointer;
		font: 750 0.82rem var(--app-font-display);
		text-decoration: none;
	}

	.primary {
		border: 0;
		background: linear-gradient(135deg, #8164ff, #6642de);
		color: #fff;
		box-shadow: 0 8px 24px #6343dc44;
	}

	.secondary {
		border: 1px solid #30375e;
		background: #11152c;
		color: #cbd1e4;
	}

	.empty-note {
		color: #8490ad;
		font-size: 0.82rem;
		line-height: 1.55;
	}

	@media (max-width: 900px) {
		.columns {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
