<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { afterNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import { badgeProgress, formatBadgeDate } from '#lib/badges.ts';
	import { formatHours, formatarDataHora, PERIODOS, type PeriodoPreset, type SessionHistory } from '#lib/hours.ts';
	import type { PerfilErros, PerfilFormValues } from '#lib/perfil.ts';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	import type { ActionData, PageData } from './$types';
	import PerfilForm from './PerfilForm.svelte';

	let { data, form }: { data: PageData; form: ActionData } = $props();

	type ResultadoSalvar = {
		values?: PerfilFormValues;
		erros?: PerfilErros;
		erro?: string;
		sucesso?: string;
	};

	let sessoesExtras = $state<SessionHistory[]>([]);
	let proximoCursorExtra = $state<string | null>(null);
	let temMaisExtra = $state(false);
	let carregouMais = $state(false);
	let carregandoMais = $state(false);
	let erroMais = $state('');

	const identidade = $derived(
		data.perfil
			? { id: data.perfil.id, nome: data.perfil.nome, email: data.perfil.email }
			: data.user
				? { id: data.user.id, nome: data.user.nome, email: data.user.email }
				: null
	);
	const sessoes = $derived([...(data.sessoes?.items ?? []), ...sessoesExtras]);
	const cursor = $derived(proximoCursorExtra ?? data.sessoes?.next_cursor ?? null);
	const temMaisSessoes = $derived(carregouMais ? temMaisExtra : (data.sessoes?.has_more ?? false));
	const obtidas = $derived(data.conquistas?.achievements.filter((item) => item.award_id) ?? []);
	const proximas = $derived(
		(data.conquistas?.achievements ?? [])
			.filter(
				(item) =>
					!item.award_id && item.completed_seconds !== null && item.target_seconds !== null
			)
			.sort((a, b) => (badgeProgress(b) ?? 0) - (badgeProgress(a) ?? 0))
			.slice(0, 3)
	);
	const totalNoPeriodo = $derived(data.resumo?.total_duration_seconds ?? 0);
	const temHoras = $derived(Boolean(data.resumo) && totalNoPeriodo > 0);
	const resultadoSalvar = $derived.by<ResultadoSalvar | null>(() => {
		const resultado = form as Record<string, unknown> | null | undefined;
		if (!resultado || typeof resultado !== 'object') return null;
		return 'values' in resultado || 'erros' in resultado || 'sucesso' in resultado
			? (resultado as ResultadoSalvar)
			: null;
	});

	afterNavigate(() => {
		sessoesExtras = [];
		proximoCursorExtra = null;
		temMaisExtra = false;
		carregouMais = false;
		carregandoMais = false;
		erroMais = '';
	});

	function hrefPeriodo(periodo: PeriodoPreset): string {
		const parametros = new URLSearchParams();
		if (periodo !== 'tudo') parametros.set('periodo', periodo);
		if (data.filtros.projeto) parametros.set('projeto', data.filtros.projeto);
		const query = parametros.toString();
		return query ? `/perfil?${query}` : '/perfil';
	}

	const carregarMais: SubmitFunction = () => {
		carregandoMais = true;
		erroMais = '';
		return async ({ result, update }) => {
			carregandoMais = false;
			if (result.type === 'success') {
				const payload = (result.data ?? {}) as {
					itens?: SessionHistory[];
					proximoCursor?: string | null;
					temMais?: boolean;
				};
				sessoesExtras = [...sessoesExtras, ...(payload.itens ?? [])];
				proximoCursorExtra = payload.proximoCursor ?? null;
				temMaisExtra = payload.temMais === true;
				carregouMais = true;
				return;
			}
			if (result.type === 'failure') {
				erroMais = 'Não foi possível carregar mais sessões. Tente novamente.';
				return;
			}
			await update();
		};
	};
</script>

<svelte:head>
	<title>Perfil | UniLaunch</title>
	<meta name="description" content="Seus dados acadêmicos, horas trabalhadas e conquistas." />
</svelte:head>

<main class="min-h-[calc(100vh-4.4rem)] bg-background px-4 py-10 text-foreground sm:px-6">
	<div class="mx-auto flex w-full max-w-5xl flex-col gap-6">
		{#if identidade}
			<header
				class="relative overflow-hidden rounded-3xl border border-border"
				style="background: var(--profile-cover-bg), var(--profile-shell-bg);"
			>
				<div
					aria-hidden="true"
					class="pointer-events-none absolute inset-0"
					style="background: var(--profile-cover-glow);"
				></div>
				<div class="relative flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:p-8">
					<span
						class="grid size-20 shrink-0 place-items-center rounded-full border border-white/20 bg-primary text-3xl font-extrabold text-primary-foreground shadow-[var(--glow-primary)]"
						aria-hidden="true"
					>
						{authorInitial(identidade)}
					</span>
					<div class="min-w-0">
						<p class="text-[0.7rem] font-bold uppercase tracking-[0.2em] text-accent">Perfil</p>
						<h1 class="truncate text-3xl font-extrabold tracking-tight sm:text-4xl">
							{authorDisplayName(identidade)}
						</h1>
						<p class="mt-1 truncate text-sm text-muted-foreground">{identidade.email}</p>
						{#if data.perfil?.curso}
							<p class="mt-2 inline-flex rounded-full border border-border bg-card/70 px-3 py-1 text-xs font-semibold text-foreground">
								{data.perfil.curso.nome}{data.perfil.semestre ? ` · ${data.perfil.semestre}º semestre` : ''}
							</p>
						{:else if data.perfil}
							<p class="mt-2 text-xs text-muted-foreground">Complete seus dados acadêmicos para contextualizar seu Perfil.</p>
						{/if}
					</div>
				</div>
			</header>
		{/if}

		{#if data.perfilIndisponivel || !data.perfil}
			<section class="rounded-2xl border border-destructive/30 bg-card/80 p-6" role="alert" aria-labelledby="perfil-indisponivel">
				<h2 id="perfil-indisponivel" class="text-lg font-bold">Não foi possível carregar seus dados acadêmicos</h2>
				<p class="mt-1 text-sm text-muted-foreground">O serviço do Perfil está indisponível no momento.</p>
				<a class="mt-4 inline-flex rounded-md border border-border px-3 py-2 text-sm font-semibold text-accent transition-colors hover:bg-surface-soft" href={page.url.pathname + page.url.search}>
					Tentar novamente
				</a>
			</section>
		{:else}
			<PerfilForm perfil={data.perfil} form={resultadoSalvar} />
		{/if}

		<section class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7" aria-labelledby="horas-titulo">
			<div class="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
				<header>
					<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Companion</p>
					<h2 id="horas-titulo" class="text-xl font-bold">Horas trabalhadas</h2>
					<p class="mt-1 text-sm text-muted-foreground">Somente sessões encerradas entram no total.</p>
				</header>
				<div class="flex flex-col gap-3 sm:items-end">
					<nav aria-label="Filtrar horas por período" class="flex flex-wrap gap-1">
						{#each PERIODOS as periodo (periodo.value)}
							<a
								href={hrefPeriodo(periodo.value)}
								class="rounded-md border px-3 py-1.5 text-xs font-bold transition-colors focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 {data.filtros.periodo === periodo.value ? 'border-border-strong bg-primary/20 text-foreground' : 'border-border text-muted-foreground hover:bg-surface-soft'}"
								aria-current={data.filtros.periodo === periodo.value ? 'page' : undefined}
							>
								{periodo.label}
							</a>
						{/each}
					</nav>
					<form method="GET" action="/perfil" class="flex flex-wrap items-end gap-2">
						<input type="hidden" name="periodo" value={data.filtros.periodo} />
						<label class="flex flex-col gap-1 text-xs font-semibold text-muted-foreground" for="filtro-projeto">
							Projeto
							<select
								id="filtro-projeto"
								name="projeto"
								class="h-10 min-w-44 rounded-md border border-border bg-input-background px-2 text-sm font-normal text-foreground focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2"
							>
								<option value="" selected={!data.filtros.projeto}>Todos os projetos</option>
								{#each data.projetos as projeto (projeto.id)}
									<option value={projeto.id} selected={data.filtros.projeto === projeto.id}>{projeto.title}</option>
								{/each}
							</select>
						</label>
						<button
							type="submit"
							class="h-10 rounded-md border border-border bg-surface-soft px-3 text-sm font-semibold text-foreground transition-colors hover:bg-surface-strong focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2"
						>
							Filtrar
						</button>
					</form>
				</div>
			</div>

			{#if data.resumoIndisponivel || !data.resumo}
				<div class="mt-5 rounded-xl border border-destructive/30 bg-destructive/5 p-4" role="alert">
					<p class="text-sm font-semibold text-foreground">Não foi possível carregar suas horas.</p>
					<a class="mt-2 inline-block text-sm font-semibold text-accent hover:underline" href={page.url.pathname + page.url.search}>Tentar novamente</a>
				</div>
			{:else}
				<div class="mt-5 grid gap-4 sm:grid-cols-3">
					<div class="rounded-xl border border-border bg-surface-soft/60 p-4">
						<p class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Total no período</p>
						<p class="mt-1 text-2xl font-extrabold text-foreground">{formatHours(totalNoPeriodo)}</p>
					</div>
					<div class="rounded-xl border border-border bg-surface-soft/60 p-4">
						<p class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sessões encerradas</p>
						<p class="mt-1 text-2xl font-extrabold text-foreground">{data.resumo.sessions_count}</p>
					</div>
					<div class="rounded-xl border border-border bg-surface-soft/60 p-4">
						<p class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Projetos com horas</p>
						<p class="mt-1 text-2xl font-extrabold text-foreground">{data.resumo.projects.length}</p>
					</div>
				</div>

				{#if temHoras}
					<h3 class="mt-6 text-sm font-bold text-foreground">Por projeto</h3>
					<ul class="mt-2 divide-y divide-border rounded-xl border border-border">
						{#each data.resumo.projects as projeto (projeto.board_id)}
							<li class="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
								<span class="text-sm font-semibold text-foreground">{projeto.board_title}</span>
								<span class="text-sm text-muted-foreground">
									{formatHours(projeto.total_duration_seconds)} · {projeto.sessions_count}
									{projeto.sessions_count === 1 ? 'sessão' : 'sessões'}
								</span>
							</li>
						{/each}
					</ul>
				{:else if !data.sessaoAtiva}
					<div class="mt-5 rounded-xl border border-border bg-surface-soft/40 p-5">
						<p class="font-semibold">Você ainda não tem horas encerradas neste período.</p>
						<p class="mt-1 text-sm text-muted-foreground">Inicie uma sessão no Companion para começar a somar horas.</p>
					</div>
				{/if}
			{/if}

			{#if data.sessaoAtiva}
				<div class="mt-5 rounded-xl border border-cyan-400/30 bg-cyan-400/5 p-4" aria-labelledby="sessao-ativa-titulo">
					<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-cyan-300">Sessão ativa · fora do total</p>
					<h3 id="sessao-ativa-titulo" class="mt-1 text-base font-bold">
						{data.sessaoAtiva.task_title ?? 'Sessão sem tarefa'}
					</h3>
					<p class="mt-1 text-sm text-muted-foreground">
						{data.sessaoAtiva.board_title ?? 'Projeto'} · iniciada em {formatarDataHora(data.sessaoAtiva.started_at)}
					</p>
					<p class="mt-1 text-xs text-muted-foreground">Ela só entra no total quando for encerrada no Companion.</p>
				</div>
			{/if}
		</section>

		<section class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7" aria-labelledby="historico-titulo">
			<div class="flex items-start justify-between gap-3">
				<div>
					<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Histórico de horas</p>
					<h2 id="historico-titulo" class="text-xl font-bold">Sessões encerradas</h2>
				</div>
				{#if sessoes.length}
					<span class="shrink-0 text-xs text-muted-foreground">{sessoes.length} carregadas</span>
				{/if}
			</div>

			<p class="sr-only" role="status">{carregandoMais ? 'Carregando mais sessões…' : ''}</p>

			{#if data.sessoesIndisponiveis}
				<div class="mt-4 rounded-xl border border-destructive/30 bg-destructive/5 p-4" role="alert">
					<p class="text-sm font-semibold">Não foi possível carregar o histórico.</p>
					<a class="mt-2 inline-block text-sm font-semibold text-accent hover:underline" href={page.url.pathname + page.url.search}>Tentar novamente</a>
				</div>
			{:else if sessoes.length === 0}
				<div class="mt-4 rounded-xl border border-border bg-surface-soft/40 p-5">
					<p class="font-semibold">Nenhuma sessão encerrada neste período.</p>
					<p class="mt-1 text-sm text-muted-foreground">Ajuste o filtro de período ou projeto para ver outros registros.</p>
				</div>
			{:else}
				<ol id="historico-sessoes" class="mt-4 divide-y divide-border rounded-xl border border-border" aria-live={carregandoMais ? 'polite' : undefined}>
					{#each sessoes as sessao (sessao.id)}
						<li class="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
							<div class="min-w-0">
								<p class="truncate text-sm font-semibold text-foreground">{sessao.task_title ?? 'Sessão sem tarefa'}</p>
								<p class="truncate text-xs text-muted-foreground">{sessao.board_title}</p>
							</div>
							<div class="flex shrink-0 items-center gap-3 text-xs text-muted-foreground">
								<time datetime={sessao.started_at}>{formatarDataHora(sessao.started_at)}</time>
								<span aria-hidden="true">–</span>
								<time datetime={sessao.ended_at}>{formatarDataHora(sessao.ended_at)}</time>
								<strong class="text-sm text-foreground">{formatHours(sessao.duration_seconds)}</strong>
							</div>
						</li>
					{/each}
				</ol>
			{/if}

			{#if erroMais}
				<p class="mt-3 text-sm font-medium text-destructive" role="alert">{erroMais}</p>
			{/if}

			{#if temMaisSessoes && cursor}
				<form method="POST" action="?/mais" use:enhance={carregarMais} class="mt-4 flex justify-center">
					<input type="hidden" name="cursor" value={cursor} />
					<input type="hidden" name="periodo" value={data.filtros.periodo} />
					<input type="hidden" name="projeto" value={data.filtros.projeto ?? ''} />
					<button
						type="submit"
						disabled={carregandoMais}
						aria-controls="historico-sessoes"
						aria-busy={carregandoMais}
						class="rounded-md border border-border bg-surface-soft px-4 py-2 text-sm font-semibold text-foreground transition-colors hover:bg-surface-strong focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 disabled:opacity-60"
					>
						{carregandoMais ? 'Carregando…' : 'Carregar mais'}
					</button>
				</form>
			{/if}
		</section>

		<section class="rounded-2xl border border-border bg-card/80 p-5 sm:p-7" aria-labelledby="conquistas-titulo">
			<div class="flex items-start justify-between gap-3">
				<div>
					<p class="text-[0.7rem] font-bold uppercase tracking-[0.18em] text-accent">Sua jornada</p>
					<h2 id="conquistas-titulo" class="text-xl font-bold">Conquistas</h2>
				</div>
				<a
					href="/conquistas"
					class="shrink-0 rounded-md border border-border px-3 py-1.5 text-xs font-bold text-accent transition-colors hover:bg-surface-soft focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2"
				>
					Ver todas
				</a>
			</div>

			{#if data.conquistasIndisponiveis}
				<div class="mt-4 rounded-xl border border-border bg-surface-soft/40 p-4" role="status">
					<p class="text-sm font-semibold">O resumo de conquistas está indisponível agora.</p>
					<a class="mt-2 inline-block text-sm font-semibold text-accent hover:underline" href="/conquistas">Abrir Conquistas</a>
				</div>
			{:else if !obtidas.length && !proximas.length}
				<div class="mt-4 rounded-xl border border-border bg-surface-soft/40 p-5">
					<p class="font-semibold">Sua coleção começa agora.</p>
					<p class="mt-1 text-sm text-muted-foreground">Trabalhe nas tarefas do Companion para desbloquear as primeiras conquistas.</p>
				</div>
			{:else}
				<div class="mt-4 flex flex-wrap items-baseline gap-2">
					<strong class="text-2xl font-extrabold">{obtidas.length}</strong>
					<span class="text-sm text-muted-foreground">{obtidas.length === 1 ? 'conquista obtida' : 'conquistas obtidas'}</span>
				</div>
				{#if obtidas.length}
					<ul class="mt-3 flex flex-wrap gap-2">
						{#each obtidas.slice(0, 6) as conquista (conquista.badge.id)}
							<li class="rounded-full border border-border bg-surface-soft px-3 py-1 text-xs font-semibold">
								{conquista.badge.name}
								{#if conquista.awarded_at}
									<span class="ml-1 font-normal text-muted-foreground">· {formatBadgeDate(conquista.awarded_at)}</span>
								{/if}
							</li>
						{/each}
					</ul>
				{/if}
				{#if proximas.length}
					<h3 class="mt-5 text-sm font-bold">Próximos marcos</h3>
					<ul class="mt-2 grid gap-3 sm:grid-cols-3">
						{#each proximas as conquista (conquista.badge.id)}
							{@const progresso = badgeProgress(conquista) ?? 0}
							<li class="rounded-xl border border-border bg-surface-soft/50 p-3">
								<p class="truncate text-sm font-semibold">{conquista.badge.name}</p>
								<p class="mt-1 text-xs text-muted-foreground">
									{formatHours(conquista.completed_seconds ?? 0)} de {formatHours(conquista.target_seconds ?? 0)}
								</p>
								<progress class="mt-2 block h-1.5 w-full appearance-none overflow-hidden rounded-full" value={progresso} max="100" aria-label={`Progresso de ${conquista.badge.name}: ${progresso}%`}>
								</progress>
								<p class="mt-1 text-right text-xs font-bold text-accent">{progresso}%</p>
							</li>
						{/each}
					</ul>
				{/if}
			{/if}
		</section>
	</div>
</main>
