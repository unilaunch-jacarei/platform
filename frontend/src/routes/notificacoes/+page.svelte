<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { afterNavigate, invalidate } from '$app/navigation';
	import { navigating } from '$app/state';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import {
		markAllNotificationsRead,
		markNotificationRead,
		notificationPathLabel,
		type Notificacao
	} from '#lib/notificacoes.ts';
	import { authorDisplayName, formatPostDate } from '#lib/social.ts';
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

	function rotuloDia(iso: string): string {
		const data = new Date(iso);
		const hoje = new Date();
		const dia = (valor: Date) => valor.toDateString();
		if (dia(data) === dia(hoje)) return 'Hoje';
		const ontem = new Date(hoje);
		ontem.setDate(hoje.getDate() - 1);
		if (dia(data) === dia(ontem)) return 'Ontem';
		return data.toLocaleDateString('pt-BR', { day: '2-digit', month: 'long' });
	}

	const baseItems = $derived(unicos([...(data.page?.items ?? []), ...appended]));
	const items = $derived(baseItems.map((item) => readOverrides[item.id] ?? item));
	const grupos = $derived.by(() => {
		const mapa = new Map<string, Notificacao[]>();
		for (const item of items) {
			const rotulo = rotuloDia(item.created_at);
			const atual = mapa.get(rotulo) ?? [];
			atual.push(item);
			mapa.set(rotulo, atual);
		}
		return [...mapa.entries()].map(([rotulo, itens]) => ({ rotulo, itens }));
	});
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
	<header class="page-head">
		<div>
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
		<section class="notice alert" role="alert">
			<h2>Não foi possível carregar as notificações</h2>
			<p>O serviço de notificações está indisponível no momento. Tente novamente em instantes.</p>
			<a class="text-link" href="/notificacoes">Tentar novamente</a>
		</section>
	{:else}
		<div id="notificacoes-resultados" class="results" class:busy={isBusy} aria-busy={isBusy}>
			{#if items.length === 0}
				<section class="notice">
					<h2>Tudo em dia</h2>
					<p>
						Você não tem notificações no momento. Quando alguém interagir com você, as novidades
						aparecem aqui.
					</p>
				</section>
			{:else}
				{#each grupos as grupo (grupo.rotulo)}
					<section class="grupo" aria-label={grupo.rotulo}>
						<h2 class="grupo-titulo">{grupo.rotulo}</h2>
						<ul class="lista">
							{#each grupo.itens as item (item.id)}
								<li class="item" class:nao-lida={!item.is_read}>
									{#if item.actor}
										<span class="avatar" aria-hidden="true">
											<ImagemDePerfil
												nome={item.actor.nome}
												email={item.actor.email}
												imagem={item.actor.imagem}
												tamanho={64}
												classe="h-full w-full"
											/>
										</span>
									{:else}
										<span class="avatar sistema" aria-hidden="true">U</span>
									{/if}

									<div class="conteudo">
										<div class="cabecalho">
											<strong class="autor">
												{item.actor ? authorDisplayName(item.actor) : 'UniLaunch'}
											</strong>
											{#if !item.is_read}
												<span class="nao-lida-marca" aria-hidden="true"></span>
												<span class="sr-only">Não lida</span>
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
					</section>
				{/each}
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
		min-height: calc(100vh - 4rem);
		box-sizing: border-box;
		max-width: 78rem;
		margin: 0 auto;
		padding: 2.75rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.page-head {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 1rem;
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border);
	}

	h1 {
		margin: 0;
		font: 700 clamp(2rem, 4vw, 2.75rem) var(--app-font-display);
		letter-spacing: -0.045em;
		line-height: 1.05;
	}

	.page-head p {
		margin: 0.5rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.92rem;
		line-height: 1.55;
	}

	.mark-all button,
	.more-form button {
		border: 1px solid var(--border);
		border-radius: 0.35rem;
		padding: 0.5rem 0.85rem;
		background: transparent;
		color: var(--foreground);
		cursor: pointer;
		font: 600 0.8rem var(--app-font-body);
		white-space: nowrap;
	}

	.mark-all button:hover:not(:disabled),
	.more-form button:hover:not(:disabled) {
		border-color: var(--primary);
	}

	.mark-all button:disabled,
	.more-form button:disabled {
		cursor: wait;
		opacity: 0.6;
	}

	.results {
		transition: opacity 0.15s;
	}

	.results.busy {
		opacity: 0.55;
	}

	.grupo {
		margin-top: 1.5rem;
	}

	.grupo-titulo {
		margin: 0 0 0.35rem;
		color: var(--muted-foreground);
		font: 600 0.78rem var(--app-font-body);
	}

	.lista {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.item {
		display: grid;
		grid-template-columns: 2.2rem minmax(0, 1fr);
		gap: 0.85rem;
		border-left: 2px solid transparent;
		border-bottom: 1px solid var(--border);
		padding: 0.9rem 0 0.9rem 0.85rem;
	}

	.item.nao-lida {
		border-left-color: var(--primary);
	}

	.avatar {
		display: grid;
		width: 2.2rem;
		height: 2.2rem;
		place-items: center;
		overflow: hidden;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 700 0.82rem var(--app-font-display);
	}

	.avatar.sistema {
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.conteudo {
		min-width: 0;
	}

	.cabecalho,
	.rodape {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.autor {
		font: 650 0.88rem var(--app-font-display);
	}

	.nao-lida-marca {
		width: 0.4rem;
		height: 0.4rem;
		border-radius: 50%;
		background: var(--primary);
	}

	.descricao {
		margin: 0.15rem 0 0;
		color: var(--foreground);
		font-size: 0.88rem;
		line-height: 1.5;
	}

	.curtidas {
		margin: 0.2rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.76rem;
	}

	.rodape {
		margin-top: 0.4rem;
		color: var(--muted-foreground);
		font-size: 0.74rem;
	}

	.rodape time {
		color: var(--muted-foreground);
	}

	.modulo {
		color: var(--primary-text);
		font-weight: 600;
		text-decoration: none;
	}

	.modulo:hover {
		text-decoration: underline;
	}

	.rodape form {
		margin-left: auto;
	}

	.marcar {
		border: 0;
		padding: 0.15rem 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font: 600 0.74rem var(--app-font-body);
	}

	.marcar:hover:not(:disabled) {
		color: var(--primary-text);
		text-decoration: underline;
	}

	.marcar:disabled {
		cursor: wait;
		opacity: 0.6;
	}

	.notice {
		margin-top: 1.5rem;
		border-left: 2px solid var(--primary);
		padding: 0.9rem 1rem;
		background: var(--surface-soft);
	}

	.notice h2 {
		margin: 0;
		font: 700 1rem var(--app-font-display);
	}

	.notice p {
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.86rem;
		line-height: 1.55;
	}

	.alert {
		border-left-color: var(--destructive);
	}

	.alert h2 {
		color: var(--destructive);
	}

	.text-link {
		display: inline-block;
		margin-top: 0.4rem;
		color: var(--primary-text);
		font-size: 0.82rem;
		font-weight: 600;
		text-decoration: none;
	}

	.text-link:hover {
		text-decoration: underline;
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
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	@media (max-width: 640px) {
		.page-head {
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
