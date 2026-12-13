<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { afterNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import { badgeProgress, formatBadgeDate } from '#lib/badges.ts';
	import { formatHours, formatarDataHora, PERIODOS, type PeriodoPreset, type SessionHistory } from '#lib/hours.ts';
	import {
		imagemDePerfilSrcset,
		imagemDePerfilUrl,
		type PerfilErros,
		type PerfilFormValues
	} from '#lib/perfil.ts';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	import type { ActionData, PageData } from './$types';
	import ImagemDePerfilEditor from './ImagemDePerfilEditor.svelte';
	import PerfilForm from './PerfilForm.svelte';

	let { data, form }: { data: PageData; form: ActionData } = $props();

	type ResultadoSalvar = {
		values?: PerfilFormValues;
		erros?: PerfilErros;
		erro?: string;
		sucesso?: string;
	};

	type ResultadoImagem = {
		erroImagem?: string;
		sucessoImagem?: string;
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
	const resultadoImagem = $derived.by<ResultadoImagem | null>(() => {
		const resultado = form as Record<string, unknown> | null | undefined;
		if (!resultado || typeof resultado !== 'object') return null;
		return 'erroImagem' in resultado || 'sucessoImagem' in resultado
			? (resultado as ResultadoImagem)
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

	function intervalo(inicio: string, fim: string): string {
		const a = new Date(inicio);
		const b = new Date(fim);
		const hora = (valor: Date) =>
			valor.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
		const dia = (valor: Date) =>
			valor.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' }).replace('.', '');
		const mesmoDia = a.toDateString() === b.toDateString();
		return mesmoDia
			? `${dia(a)}, ${hora(a)} – ${hora(b)}`
			: `${dia(a)}, ${hora(a)} – ${dia(b)}, ${hora(b)}`;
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

<main class="perfil-page">
	{#if identidade}
		<header class="identity">
			{#if data.perfil?.imagem}
				<img
					class="initial"
					src={imagemDePerfilUrl(data.perfil.imagem.versao, 512)}
					srcset={imagemDePerfilSrcset(data.perfil.imagem.versao)}
					sizes="4.5rem"
					alt=""
					width="512"
					height="512"
				/>
			{:else}
				<span class="initial" aria-hidden="true">{authorInitial(identidade)}</span>
			{/if}
			<div class="identity-copy">
				<h1>{authorDisplayName(identidade)}</h1>
				<p class="identity-email">{identidade.email}</p>
				{#if data.perfil?.curso}
					<p class="identity-course">
						{data.perfil.curso.nome}{data.perfil.semestre ? ` · ${data.perfil.semestre}º semestre` : ''}
					</p>
				{:else if data.perfil}
					<p class="identity-course">Complete seus dados acadêmicos para contextualizar seu Perfil.</p>
				{/if}
			</div>
		</header>
	{/if}

	{#if data.perfilIndisponivel || !data.perfil}
		<section class="notice alert" role="alert" aria-labelledby="perfil-indisponivel">
			<h2 id="perfil-indisponivel">Não foi possível carregar seus dados acadêmicos</h2>
			<p>O serviço do Perfil está indisponível no momento.</p>
			<a class="text-link" href={page.url.pathname + page.url.search}>Tentar novamente</a>
		</section>
	{:else}
		<ImagemDePerfilEditor perfil={data.perfil} form={resultadoImagem} />
		<PerfilForm perfil={data.perfil} form={resultadoSalvar} />
	{/if}

	<section class="section" aria-labelledby="horas-titulo">
		<div class="section-head horas-head">
			<div>
				<h2 id="horas-titulo">Horas trabalhadas</h2>
				<p class="section-sub">Somente sessões encerradas entram no total.</p>
			</div>
			<div class="hours-controls">
				<nav aria-label="Filtrar horas por período" class="segmented">
					{#each PERIODOS as periodo (periodo.value)}
						<a
							href={hrefPeriodo(periodo.value)}
							aria-current={data.filtros.periodo === periodo.value ? 'page' : undefined}
						>
							{periodo.label}
						</a>
					{/each}
				</nav>
				<form method="GET" action="/perfil" class="project-filter">
					<input type="hidden" name="periodo" value={data.filtros.periodo} />
					<label class="sr-only" for="filtro-projeto">Projeto</label>
					<select id="filtro-projeto" name="projeto">
						<option value="" selected={!data.filtros.projeto}>Todos os projetos</option>
						{#each data.projetos as projeto (projeto.id)}
							<option value={projeto.id} selected={data.filtros.projeto === projeto.id}>{projeto.title}</option>
						{/each}
					</select>
					<button type="submit" class="button quiet">Filtrar</button>
				</form>
			</div>
		</div>

		{#if data.resumoIndisponivel || !data.resumo}
			<div class="notice alert" role="alert">
				<p>Não foi possível carregar suas horas.</p>
				<a class="text-link" href={page.url.pathname + page.url.search}>Tentar novamente</a>
			</div>
		{:else}
			<dl class="hours-ledger">
				<div>
					<dt>Total no período</dt>
					<dd>{formatHours(totalNoPeriodo)}</dd>
				</div>
				<div>
					<dt>Sessões encerradas</dt>
					<dd>{data.resumo.sessions_count}</dd>
				</div>
				<div>
					<dt>Projetos com horas</dt>
					<dd>{data.resumo.projects.length}</dd>
				</div>
			</dl>

			{#if temHoras}
				<ul class="project-list" aria-label="Horas por projeto">
					{#each data.resumo.projects as projeto (projeto.board_id)}
						<li>
							<span>{projeto.board_title}</span>
							<span class="project-meta">
								{formatHours(projeto.total_duration_seconds)} · {projeto.sessions_count}
								{projeto.sessions_count === 1 ? 'sessão' : 'sessões'}
							</span>
						</li>
					{/each}
				</ul>
			{:else if !data.sessaoAtiva}
				<p class="empty-note">
					Você ainda não tem horas encerradas neste período. Inicie uma sessão no Companion
					para começar a somar horas.
				</p>
			{/if}
		{/if}

		{#if data.sessaoAtiva}
			<div class="notice active-session" aria-labelledby="sessao-ativa-titulo">
				<p class="notice-label">Sessão ativa · fora do total</p>
				<h3 id="sessao-ativa-titulo">{data.sessaoAtiva.task_title ?? 'Sessão sem tarefa'}</h3>
				<p>
					{data.sessaoAtiva.board_title ?? 'Projeto'} · iniciada em {formatarDataHora(data.sessaoAtiva.started_at)}
				</p>
				<p>Ela só entra no total quando for encerrada no Companion.</p>
			</div>
		{/if}
	</section>

	<section class="section" aria-labelledby="historico-titulo">
		<div class="section-head">
			<div>
				<h2 id="historico-titulo">Sessões encerradas</h2>
				<p class="section-sub">
					{#if sessoes.length}{sessoes.length} carregadas{:else}Seu histórico de horas aparece aqui.{/if}
				</p>
			</div>
		</div>

		<p class="sr-only" role="status">{carregandoMais ? 'Carregando mais sessões…' : ''}</p>

		{#if data.sessoesIndisponiveis}
			<div class="notice alert" role="alert">
				<p>Não foi possível carregar o histórico.</p>
				<a class="text-link" href={page.url.pathname + page.url.search}>Tentar novamente</a>
			</div>
		{:else if sessoes.length === 0}
			<p class="empty-note">
				Nenhuma sessão encerrada neste período. Ajuste o filtro de período ou projeto para ver
				outros registros.
			</p>
		{:else}
			<ol id="historico-sessoes" class="session-list" aria-live={carregandoMais ? 'polite' : undefined}>
				{#each sessoes as sessao (sessao.id)}
					<li class="session">
						<div class="session-title">
							<p>{sessao.task_title ?? 'Sessão sem tarefa'}</p>
							<span>{sessao.board_title}</span>
						</div>
						<time class="session-time" datetime={sessao.started_at}>
							{intervalo(sessao.started_at, sessao.ended_at)}
						</time>
						<strong class="session-duration">{formatHours(sessao.duration_seconds)}</strong>
					</li>
				{/each}
			</ol>
		{/if}

		{#if erroMais}
			<p class="form-error" role="alert">{erroMais}</p>
		{/if}

		{#if temMaisSessoes && cursor}
			<form method="POST" action="?/mais" use:enhance={carregarMais} class="load-more">
				<input type="hidden" name="cursor" value={cursor} />
				<input type="hidden" name="periodo" value={data.filtros.periodo} />
				<input type="hidden" name="projeto" value={data.filtros.projeto ?? ''} />
				<button
					type="submit"
					disabled={carregandoMais}
					aria-controls="historico-sessoes"
					aria-busy={carregandoMais}
					class="button quiet"
				>
					{carregandoMais ? 'Carregando…' : 'Carregar mais'}
				</button>
			</form>
		{/if}
	</section>

	<section class="section" aria-labelledby="conquistas-titulo">
		<div class="section-head">
			<div>
				<h2 id="conquistas-titulo">Conquistas</h2>
				<p class="section-sub">Sua jornada até aqui.</p>
			</div>
			<a href="/conquistas" class="text-link">Ver todas</a>
		</div>

		{#if data.conquistasIndisponiveis}
			<div class="notice" role="status">
				<p>O resumo de conquistas está indisponível agora.</p>
				<a class="text-link" href="/conquistas">Abrir Conquistas</a>
			</div>
		{:else if !obtidas.length && !proximas.length}
			<p class="empty-note">
				Sua coleção começa agora. Trabalhe nas tarefas do Companion para desbloquear as
				primeiras conquistas.
			</p>
		{:else}
			<p class="badge-count">
				<strong>{obtidas.length}</strong>
				<span>{obtidas.length === 1 ? 'conquista obtida' : 'conquistas obtidas'}</span>
			</p>
			{#if obtidas.length}
				<ul class="chips" aria-label="Conquistas obtidas">
					{#each obtidas.slice(0, 6) as conquista (conquista.badge.id)}
						<li class="chip">
							{conquista.badge.name}
							{#if conquista.awarded_at}
								<span>· {formatBadgeDate(conquista.awarded_at)}</span>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
			{#if proximas.length}
				<h3 class="subheading">Próximos marcos</h3>
				<ul class="milestones">
					{#each proximas as conquista (conquista.badge.id)}
						{@const progresso = badgeProgress(conquista) ?? 0}
						<li class="milestone">
							<div class="milestone-head">
								<p>{conquista.badge.name}</p>
								<span>{progresso}%</span>
							</div>
							<p class="milestone-meta">
								{formatHours(conquista.completed_seconds ?? 0)} de {formatHours(conquista.target_seconds ?? 0)}
							</p>
							<progress class="milestone-progress" value={progresso} max="100" aria-label={`Progresso de ${conquista.badge.name}: ${progresso}%`}></progress>
						</li>
					{/each}
				</ul>
			{/if}
		{/if}
	</section>
</main>

<style>
	.perfil-page {
		min-height: calc(100vh - 4rem);
		box-sizing: border-box;
		max-width: 78rem;
		margin: 0 auto;
		padding: 2.75rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.identity {
		display: flex;
		align-items: center;
		gap: 1.25rem;
		box-sizing: border-box;
		border-radius: 0.5rem;
		padding: 1.6rem clamp(1.2rem, 3vw, 2rem);
		background: linear-gradient(
			115deg,
			var(--primary) 0%,
			color-mix(in srgb, var(--primary) 55%, #170c33) 100%
		);
		color: #fff;
	}

	.initial {
		display: grid;
		width: 4.5rem;
		height: 4.5rem;
		flex: 0 0 auto;
		place-items: center;
		border-radius: 50%;
		background: rgba(255, 255, 255, 0.16);
		object-fit: cover;
		font: 700 1.9rem var(--app-font-display);
	}

	img.initial {
		border: 1px solid rgba(255, 255, 255, 0.35);
		background: #170c33;
	}

	.identity-copy {
		min-width: 0;
	}

	.identity h1 {
		margin: 0;
		font: 700 clamp(1.7rem, 3vw, 2.35rem) var(--app-font-display);
		letter-spacing: -0.04em;
		line-height: 1.1;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.identity-email {
		margin: 0.3rem 0 0;
		color: rgba(255, 255, 255, 0.9);
		font-size: 0.85rem;
	}

	.identity-course {
		margin: 0.5rem 0 0;
		color: rgba(255, 255, 255, 0.92);
		font-size: 0.8rem;
		font-weight: 600;
	}

	.section {
		margin-top: 2.25rem;
		border-top: 1px solid var(--border);
		padding-top: 1.4rem;
	}

	.section-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.25rem;
	}

	.horas-head {
		flex-wrap: wrap;
	}

	h2 {
		margin: 0;
		font: 700 1.15rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.section-sub {
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.84rem;
	}

	.hours-controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 1rem;
	}

	.segmented {
		display: flex;
		flex-wrap: wrap;
		gap: 1.1rem;
	}

	.segmented a {
		border-bottom: 2px solid transparent;
		padding: 0.2rem 0;
		color: var(--muted-foreground);
		font-size: 0.8rem;
		font-weight: 600;
		text-decoration: none;
	}

	.segmented a[aria-current="page"] {
		border-bottom-color: var(--primary);
		color: var(--foreground);
	}

	.segmented a:focus-visible,
	.text-link:focus-visible,
	.button:focus-visible,
	select:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.project-filter {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.project-filter select {
		height: 2.1rem;
		border: 1px solid var(--border);
		border-radius: 0.35rem;
		padding: 0 0.5rem;
		background: var(--input-background);
		color: var(--foreground);
		font-size: 0.8rem;
	}

	.button {
		border: 1px solid transparent;
		border-radius: 0.35rem;
		padding: 0.5rem 0.85rem;
		cursor: pointer;
		font: 600 0.8rem var(--app-font-body);
	}

	.button.quiet {
		border-color: var(--border);
		background: transparent;
		color: var(--foreground);
	}

	.button.quiet:hover {
		border-color: var(--primary);
	}

	.button:disabled {
		cursor: progress;
		opacity: 0.6;
	}

	.hours-ledger {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		margin: 0;
		border-top: 1px solid var(--border);
		border-bottom: 1px solid var(--border);
		padding: 0.9rem 0;
	}

	.hours-ledger div {
		border-left: 1px solid var(--border);
		padding: 0 1rem;
	}

	.hours-ledger div:first-child {
		border-left: 0;
		padding-left: 0;
	}

	.hours-ledger dt {
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.hours-ledger dd {
		margin: 0.2rem 0 0;
		font: 700 1.5rem var(--app-font-display);
		letter-spacing: -0.03em;
		font-variant-numeric: tabular-nums;
	}

	.project-list {
		margin: 0.75rem 0 0;
		padding: 0;
		list-style: none;
	}

	.project-list li {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 1rem;
		border-bottom: 1px solid var(--border);
		padding: 0.65rem 0;
		font-size: 0.86rem;
	}

	.project-list li:last-child {
		border-bottom: 0;
	}

	.project-meta {
		color: var(--muted-foreground);
		font-variant-numeric: tabular-nums;
	}

	.session-list {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.session {
		display: grid;
		grid-template-columns: minmax(0, 1.5fr) auto auto;
		align-items: center;
		gap: 1rem;
		border-bottom: 1px solid var(--border);
		padding: 0.7rem 0;
	}

	.session:last-child {
		border-bottom: 0;
	}

	.session-title {
		min-width: 0;
	}

	.session-title p {
		margin: 0;
		overflow: hidden;
		font-size: 0.87rem;
		font-weight: 600;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.session-title span {
		color: var(--muted-foreground);
		font-size: 0.74rem;
	}

	.session-time {
		color: var(--muted-foreground);
		font-size: 0.78rem;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}

	.session-duration {
		font: 700 0.9rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}

	.load-more {
		display: flex;
		justify-content: center;
		margin-top: 1rem;
	}

	.badge-count {
		display: flex;
		align-items: baseline;
		gap: 0.4rem;
		margin: 0;
	}

	.badge-count strong {
		font: 700 1.6rem var(--app-font-display);
	}

	.badge-count span {
		color: var(--muted-foreground);
		font-size: 0.84rem;
	}

	.chips {
		display: flex;
		flex-wrap: wrap;
		gap: 0.45rem;
		margin: 0.75rem 0 0;
		padding: 0;
		list-style: none;
	}

	.chip {
		border: 1px solid var(--border);
		border-radius: 999px;
		padding: 0.22rem 0.65rem;
		font-size: 0.76rem;
		font-weight: 600;
	}

	.chip span {
		color: var(--muted-foreground);
		font-weight: 400;
	}

	.subheading {
		margin: 1.4rem 0 0.5rem;
		font: 700 0.9rem var(--app-font-display);
	}

	.milestones {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 1.25rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.milestone {
		border-top: 1px solid var(--border);
		padding-top: 0.6rem;
	}

	.milestone-head {
		display: flex;
		justify-content: space-between;
		gap: 0.5rem;
		font-size: 0.84rem;
		font-weight: 600;
	}

	.milestone-head p {
		margin: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.milestone-head span {
		color: var(--primary-text);
		font-variant-numeric: tabular-nums;
	}

	.milestone-meta {
		margin: 0.2rem 0 0.45rem;
		color: var(--muted-foreground);
		font-size: 0.74rem;
	}

	.milestone-progress {
		display: block;
		width: 100%;
		height: 0.25rem;
		appearance: none;
		border: 0;
		overflow: hidden;
		border-radius: 1rem;
		background: var(--surface-soft);
	}

	.milestone-progress::-webkit-progress-bar {
		background: var(--surface-soft);
	}

	.milestone-progress::-webkit-progress-value {
		background: var(--primary);
	}

	.milestone-progress::-moz-progress-bar {
		background: var(--primary);
	}

	.notice {
		margin-top: 1rem;
		border-left: 2px solid var(--primary);
		padding: 0.85rem 1rem;
		background: var(--surface-soft);
	}

	.notice p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.84rem;
		line-height: 1.5;
	}

	.notice h2,
	.notice h3 {
		margin: 0 0 0.2rem;
		font: 700 1rem var(--app-font-display);
	}

	.notice-label {
		margin-bottom: 0.2rem !important;
		color: var(--primary-text) !important;
		font-size: 0.74rem !important;
		font-weight: 700;
	}

	.active-session {
		border-left-color: var(--primary);
	}

	.alert {
		border-left-color: var(--destructive);
	}

	.alert h2 {
		color: var(--destructive);
	}

	.text-link {
		display: inline-block;
		margin-top: 0.35rem;
		color: var(--primary-text);
		font-size: 0.82rem;
		font-weight: 600;
		text-decoration: none;
	}

	.text-link:hover {
		text-decoration: underline;
	}

	.empty-note {
		margin: 0.75rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.84rem;
		line-height: 1.55;
	}

	.form-error {
		margin: 0.75rem 0 0;
		color: var(--destructive);
		font-size: 0.82rem;
	}

	@media (max-width: 900px) {
		.milestones {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}

	@media (max-width: 700px) {
		.identity {
			align-items: flex-start;
			flex-direction: column;
		}

		.hours-ledger {
			grid-template-columns: minmax(0, 1fr);
			gap: 0.8rem;
		}

		.hours-ledger div {
			border-left: 0;
			padding: 0;
		}

		.session {
			grid-template-columns: minmax(0, 1fr) auto;
		}

		.session-time {
			grid-column: 1 / -1;
			grid-row: 2;
		}

		.milestones {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
