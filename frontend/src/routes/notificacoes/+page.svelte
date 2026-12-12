<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { afterNavigate, invalidate } from '$app/navigation';
	import { navigating } from '$app/state';
	import {
		markAllNotificationsRead,
		markNotificationRead,
		notificationPathLabel,
		type Notificacao
	} from '#lib/notificacoes.ts';
	import { authorDisplayName, authorInitial, formatPostDate } from '#lib/social.ts';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	let appended = $state<Notificacao[]>([]);
	let appendedCursor = $state<string | null>(null);
	let appendedHasMore = $state(false);
	let loadedMore = $state(false);
	let loadingMore = $state(false);
	let loadMoreError = $state('');
	let readOverrides = $state<Record<string, Notificacao>>({});
	let pendingRead = $state<Record<string, boolean>>({});
	let markingAll = $state(false);
	let actionError = $state('');
	let statusMessage = $state('');

	afterNavigate(() => {
		appended = [];
		appendedCursor = null;
		appendedHasMore = false;
		loadedMore = false;
		loadingMore = false;
		loadMoreError = '';
		readOverrides = {};
		pendingRead = {};
		markingAll = false;
		actionError = '';
		statusMessage = '';
	});

	function unicos(lista: Notificacao[]): Notificacao[] {
		const vistos = new Set<string>();
		return lista.filter((item) => {
			if (vistos.has(item.id)) return false;
			vistos.add(item.id);
			return true;
		});
	}

	const baseItems = $derived(unicos([...(data.page?.items ?? []), ...appended]));
	const items = $derived(baseItems.map((item) => readOverrides[item.id] ?? item));
	const cursor = $derived(appendedCursor ?? data.page?.next_cursor ?? null);
	const hasMore = $derived(loadedMore ? appendedHasMore : (data.page?.has_more ?? false));
	const temNaoLida = $derived(
		items.some((item) => !item.is_read) || (data.notificacoesNaoLidas ?? 0) > 0
	);
	const isBusy = $derived(
		navigating.to !== null ||
			loadingMore ||
			markingAll ||
			Object.values(pendingRead).some(Boolean)
	);

	function marcarLida(notificacao: Notificacao): SubmitFunction {
		return () => {
			if (pendingRead[notificacao.id]) return;

			const anteriores = readOverrides;
			const agora = new Date().toISOString();
			actionError = '';
			statusMessage = '';
			pendingRead = { ...pendingRead, [notificacao.id]: true };
			readOverrides = {
				...readOverrides,
				[notificacao.id]: markNotificationRead([notificacao], notificacao.id, agora)[0]
			};

			return async ({ result }) => {
				if (result.type === 'success') {
					const payload = (result.data ?? {}) as { notificacao?: Notificacao | null };
					if (payload.notificacao) {
						readOverrides = {
							...readOverrides,
							[notificacao.id]: payload.notificacao
						};
					}
					statusMessage = 'Notificação marcada como lida.';
					await invalidate('app:notificacoes');
				} else {
					readOverrides = anteriores;
					actionError =
						'Não foi possível marcar a notificação como lida. Tente novamente.';
				}

				pendingRead = { ...pendingRead, [notificacao.id]: false };
			};
		};
	}

	const marcarTodas: SubmitFunction = () => {
		if (markingAll) return;

		const anteriores = readOverrides;
		const agora = new Date().toISOString();
		actionError = '';
		statusMessage = '';
		markingAll = true;
		readOverrides = {
			...readOverrides,
			...Object.fromEntries(
				markAllNotificationsRead(items, agora).map((item) => [item.id, item])
			)
		};

		return async ({ result }) => {
			markingAll = false;

			if (result.type === 'success') {
				statusMessage = 'Todas as notificações foram marcadas como lidas.';
				await invalidate('app:notificacoes');
				return;
			}

			readOverrides = anteriores;
			actionError =
				'Não foi possível marcar todas as notificações como lidas. Tente novamente.';
		};
	};

	const loadMore: SubmitFunction = () => {
		loadingMore = true;
		loadMoreError = '';

		return async ({ result, update }) => {
			loadingMore = false;

			if (result.type === 'success') {
				const payload = (result.data ?? {}) as {
					moreItems?: Notificacao[];
					nextCursor?: string | null;
					hasMore?: boolean;
				};
				appended = [...appended, ...(payload.moreItems ?? [])];
				appendedCursor = payload.nextCursor ?? null;
				appendedHasMore = payload.hasMore === true;
				loadedMore = true;
				return;
			}

			if (result.type === 'failure') {
				loadMoreError = 'Não foi possível carregar mais notificações. Tente novamente.';
				return;
			}

			await update();
		};
	};
</script>

<svelte:head>
	<title>Notificações | UniLaunch</title>
	<meta name="description" content="Suas notificações e novidades da plataforma." />
</svelte:head>

<main class="notifications-page">
	<header class="hero">
		<div>
			<p class="eyebrow">Sua central</p>
			<h1>Notificações</h1>
			<p>Acompanhe o que aconteceu com você na plataforma.</p>
		</div>

		{#if !data.unavailable && temNaoLida}
			<form method="POST" action="?/marcarTodas" use:enhance={marcarTodas} class="mark-all">
				<button type="submit" disabled={markingAll} aria-busy={markingAll}>
					{markingAll ? 'Marcando…' : 'Marcar todas como lidas'}
				</button>
			</form>
		{/if}
	</header>

	<p class="sr-only" role="status">{statusMessage}</p>
	{#if actionError}
		<p class="alert" role="alert">{actionError}</p>
	{/if}

	{#if data.unavailable}
		<section class="state" role="alert">
			<h2>Não foi possível carregar as notificações</h2>
			<p>O serviço de notificações está indisponível no momento. Tente novamente em instantes.</p>
			<a class="retry" href="/notificacoes">Tentar novamente</a>
		</section>
	{:else}
		<div id="notificacoes-resultados" class="results" class:busy={isBusy} aria-busy={isBusy}>
			{#if items.length === 0}
				<section class="state">
					<h2>Tudo em dia</h2>
					<p>
						Você não tem notificações no momento. Quando alguém interagir com você, as novidades
						aparecem aqui.
					</p>
				</section>
			{:else}
				<ul class="lista" aria-label="Lista de notificações">
					{#each items as item (item.id)}
						<li class="item" class:nao-lida={!item.is_read}>
							<span class="avatar" class:sistema={!item.actor} aria-hidden="true">
								{item.actor ? authorInitial(item.actor) : 'U'}
							</span>

							<div class="conteudo">
								<div class="cabecalho">
									<strong class="autor">
										{item.actor ? authorDisplayName(item.actor) : 'UniLaunch'}
									</strong>
									{#if !item.is_read}
										<span class="marcador">Não lida</span>
									{/if}
								</div>

								<p class="descricao">{item.description}</p>

								{#if item.type === 'like' && item.count > 1}
									<p class="curtidas">{item.count} curtidas</p>
								{/if}

								<div class="rodape">
									<time datetime={item.created_at}>{formatPostDate(item.created_at)}</time>
									<a class="modulo" href={item.path}>{notificationPathLabel(item.path)}</a>

									{#if !item.is_read}
										<form method="POST" action="?/marcarLida" use:enhance={marcarLida(item)}>
											<input type="hidden" name="id" value={item.id} />
											<button
												type="submit"
												class="marcar"
												disabled={pendingRead[item.id] === true}
												aria-label={`Marcar a notificação “${item.description}” como lida`}
											>
												{pendingRead[item.id] ? 'Marcando…' : 'Marcar como lida'}
											</button>
										</form>
									{/if}
								</div>
							</div>
						</li>
					{/each}
				</ul>
			{/if}
		</div>

		{#if loadMoreError}
			<p class="inline-error" role="alert">{loadMoreError}</p>
		{/if}

		{#if hasMore && cursor}
			<form method="POST" action="?/more" use:enhance={loadMore} class="more-form">
				<input type="hidden" name="cursor" value={cursor} />
				<button
					type="submit"
					disabled={loadingMore}
					aria-controls="notificacoes-resultados"
					aria-busy={loadingMore}
				>
					{loadingMore ? 'Carregando…' : 'Carregar mais'}
				</button>
			</form>
		{/if}
	{/if}
</main>

<style>
	.notifications-page {
		min-height: calc(100vh - 4.4rem);
		box-sizing: border-box;
		padding: 2.5rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.hero,
	.results,
	.state,
	.more-form,
	.inline-error,
	.alert {
		max-width: 46rem;
		margin-inline: auto;
	}

	.hero {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 1.75rem;
	}

	.eyebrow {
		margin: 0 0 0.3rem;
		color: var(--accent);
		font-size: 0.68rem;
		font-weight: 800;
		letter-spacing: 0.15em;
		text-transform: uppercase;
	}

	h1 {
		margin: 0;
		font: 800 clamp(2rem, 4.5vw, 3.4rem) var(--app-font-display);
		letter-spacing: -0.05em;
	}

	.hero p:not(.eyebrow) {
		margin: 0.5rem 0 0;
		color: var(--muted-foreground);
		line-height: 1.55;
	}

	.mark-all button,
	.more-form button {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.7rem 1.1rem;
		background: var(--secondary);
		color: var(--secondary-foreground);
		cursor: pointer;
		font: 750 0.8rem var(--app-font-display);
		white-space: nowrap;
	}

	.mark-all button:hover:not(:disabled),
	.more-form button:hover:not(:disabled) {
		border-color: var(--accent);
		background: var(--accent-soft);
	}

	.mark-all button:disabled,
	.more-form button:disabled {
		cursor: wait;
		opacity: 0.65;
	}

	.results {
		transition: opacity 0.15s;
	}

	.results.busy {
		opacity: 0.55;
	}

	.lista {
		display: grid;
		gap: 0.7rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.item {
		display: flex;
		align-items: flex-start;
		gap: 0.85rem;
		border: 1px solid var(--border);
		border-radius: 0.9rem;
		padding: 1rem 1.1rem;
		background: var(--card);
	}

	.item.nao-lida {
		border-color: var(--primary);
		background: var(--accent-soft);
	}

	.avatar {
		display: grid;
		width: 2.4rem;
		height: 2.4rem;
		flex: 0 0 auto;
		place-items: center;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.9rem var(--app-font-display);
	}

	.avatar.sistema {
		background: var(--secondary);
		color: var(--secondary-foreground);
	}

	.conteudo {
		display: grid;
		flex: 1;
		gap: 0.35rem;
		min-width: 0;
	}

	.cabecalho,
	.rodape {
		display: flex;
		align-items: center;
		gap: 0.65rem;
		flex-wrap: wrap;
	}

	.autor {
		font: 750 0.88rem var(--app-font-display);
	}

	.marcador {
		border-radius: 999px;
		padding: 0.15rem 0.5rem;
		background: var(--accent-soft);
		color: var(--primary);
		font-size: 0.66rem;
		font-weight: 800;
		letter-spacing: 0.03em;
		text-transform: uppercase;
	}

	.descricao {
		margin: 0;
		color: var(--card-foreground);
		line-height: 1.5;
	}

	.curtidas {
		margin: 0;
		color: var(--accent);
		font-size: 0.74rem;
		font-weight: 750;
	}

	.rodape time {
		color: var(--muted-foreground);
		font-size: 0.74rem;
	}

	.modulo {
		color: var(--primary);
		font-size: 0.74rem;
		font-weight: 750;
		text-decoration: none;
	}

	.modulo:hover {
		text-decoration: underline;
	}

	.rodape form {
		margin-left: auto;
	}

	.marcar {
		border: 1px solid var(--border-strong);
		border-radius: 0.6rem;
		padding: 0.38rem 0.7rem;
		background: transparent;
		color: var(--primary);
		cursor: pointer;
		font: 700 0.72rem var(--app-font-body);
	}

	.marcar:hover:not(:disabled) {
		border-color: var(--accent);
		background: var(--accent-soft);
	}

	.marcar:disabled {
		cursor: wait;
		opacity: 0.65;
	}

	.state {
		display: grid;
		gap: 0.5rem;
		justify-items: start;
		border: 1px solid var(--border);
		border-radius: 0.9rem;
		padding: 1.5rem;
		background: var(--card);
	}

	.state h2 {
		margin: 0;
		font: 750 1.1rem var(--app-font-display);
	}

	.state p {
		margin: 0;
		color: var(--muted-foreground);
		line-height: 1.55;
	}

	.retry {
		margin-top: 0.4rem;
		border-radius: 0.7rem;
		padding: 0.55rem 0.9rem;
		background: var(--primary);
		color: var(--primary-foreground);
		font-size: 0.8rem;
		font-weight: 750;
		text-decoration: none;
	}

	.more-form {
		display: flex;
		justify-content: center;
		margin-top: 1.5rem;
	}

	.inline-error,
	.alert {
		margin-top: 1rem;
		color: var(--destructive);
		font-size: 0.82rem;
	}

	.alert {
		margin-bottom: 1rem;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	a:focus-visible,
	button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}

	@media (max-width: 640px) {
		.notifications-page {
			padding-inline: 1rem;
		}

		.hero {
			align-items: flex-start;
			flex-direction: column;
		}

		.mark-all,
		.mark-all button,
		.more-form button {
			width: 100%;
		}

		.rodape form {
			margin-left: 0;
		}
	}
</style>
