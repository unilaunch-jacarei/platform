<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { afterNavigate } from '$app/navigation';
	import { navigating } from '$app/state';
	import PostCard from '#lib/components/organisms/PostCard/PostCard.svelte';
	import PostComposer from '#lib/components/organisms/PostComposer/PostComposer.svelte';
	import { setPostLiked, setPostSaved } from '#lib/social-api.ts';
	import {
		mergeEngagement,
		POST_TYPE_FILTERS,
		revertLikeState,
		revertSaveState,
		toggleLikeState,
		toggleSaveState,
		type FeedAuthor,
		type FeedPost
	} from '#lib/social.ts';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	let appended = $state<FeedPost[]>([]);
	let appendedCursor = $state<string | null>(null);
	let appendedHasMore = $state(false);
	let loadedMore = $state(false);
	let loadingMore = $state(false);
	let loadMoreError = $state('');
	let postOverrides = $state<Record<string, FeedPost>>({});
	let pendingPosts = $state<Record<string, boolean>>({});
	let postErrors = $state<Record<string, string>>({});

	afterNavigate(() => {
		appended = [];
		appendedCursor = null;
		appendedHasMore = false;
		loadedMore = false;
		loadingMore = false;
		loadMoreError = '';
		postOverrides = {};
		postErrors = {};
	});

	function resetPagination() {
		appended = [];
		appendedCursor = null;
		appendedHasMore = false;
		loadedMore = false;
		loadMoreError = '';
		postOverrides = {};
		postErrors = {};
	}

	const basePosts = $derived([...(data.page?.items ?? []), ...appended]);
	const posts = $derived(basePosts.map((post) => postOverrides[post.id] ?? post));
	const cursor = $derived(appendedCursor ?? data.page?.next_cursor ?? null);
	const hasMore = $derived(loadedMore ? appendedHasMore : (data.page?.has_more ?? false));
	const isBusy = $derived(navigating.to !== null || loadingMore);
	const authenticatedUser = $derived(data.user as FeedAuthor);

	function overridePost(post: FeedPost) {
		postOverrides = { ...postOverrides, [post.id]: post };
	}

	function currentPost(post: FeedPost): FeedPost {
		return postOverrides[post.id] ?? post;
	}

	function setPending(postId: string, value: boolean) {
		pendingPosts = { ...pendingPosts, [postId]: value };
	}

	async function runToggle(
		post: FeedPost,
		optimistic: FeedPost,
		revert: (current: FeedPost) => FeedPost,
		request: () => Promise<FeedPost | null>,
		failureMessage: string
	) {
		if (pendingPosts[post.id]) return;

		setPending(post.id, true);
		postErrors = { ...postErrors, [post.id]: '' };
		overridePost(optimistic);

		const updated = await request();
		if (updated) {
			overridePost(mergeEngagement(currentPost(post), updated));
		} else {
			overridePost(revert(currentPost(post)));
			postErrors = { ...postErrors, [post.id]: failureMessage };
		}
		setPending(post.id, false);
	}

	async function toggleLike(post: FeedPost) {
		await runToggle(
			post,
			toggleLikeState(post),
			(current) => revertLikeState(current, post),
			() => setPostLiked(post.id, post.liked),
			'Não foi possível curtir. Tente novamente.'
		);
	}

	async function toggleSave(post: FeedPost) {
		await runToggle(
			post,
			toggleSaveState(post),
			(current) => revertSaveState(current, post),
			() => setPostSaved(post.id, post.saved),
			'Não foi possível salvar. Tente novamente.'
		);
	}

	function bumpComments(postId: string, delta: number) {
		const current = postOverrides[postId] ?? basePosts.find((post) => post.id === postId);
		if (!current) return;

		overridePost({
			...current,
			comments_count: Math.max(0, current.comments_count + delta)
		});
	}

	const activeFilter = $derived(
		POST_TYPE_FILTERS.find((filter) => filter.value === data.activePostType) ?? null
	);

	const retryHref = $derived(
		data.activePostType ? `/comunidade?post_type=${data.activePostType}` : '/comunidade'
	);

	const loadMore: SubmitFunction = () => {
		loadingMore = true;
		loadMoreError = '';
		return async ({ result, update }) => {
			loadingMore = false;
			if (result.type === 'success') {
				const payload = (result.data ?? {}) as {
					moreItems?: FeedPost[];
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
				loadMoreError = 'Não foi possível carregar mais publicações. Tente novamente.';
				return;
			}
			await update();
		};
	};
</script>

<svelte:head>
	<title>Comunidade | UniLaunch</title>
	<meta name="description" content="Publicações e atividades da Comunidade UniLaunch." />
</svelte:head>

<main class="community-page">
	<header class="hero">
		<div>
			<h1>Comunidade</h1>
			<p>Acompanhe as publicações e atividades da plataforma.</p>
		</div>
	</header>

	<div class="colunas">
		<div class="principal">
			{#if data.user}
				<PostComposer user={data.user} projects={data.projects} onPublished={resetPagination} />
			{/if}

			<nav class="filters" aria-label="Filtrar publicações por tipo">
				<a
					href="/comunidade"
					class:active={data.activePostType === null}
					aria-current={data.activePostType === null ? 'page' : undefined}>Todos</a
				>
				{#each POST_TYPE_FILTERS as filter (filter.value)}
					<a
						href={`/comunidade?post_type=${filter.value}`}
						class:active={data.activePostType === filter.value}
						aria-current={data.activePostType === filter.value ? 'page' : undefined}
						>{filter.label}</a
					>
				{/each}
			</nav>

			<p class="sr-only" role="status">
				{loadingMore ? 'Carregando mais publicações…' : ''}
			</p>

			{#if data.unavailable}
				<section class="state" role="alert">
					<h2>Não foi possível carregar a Comunidade</h2>
					<p>O serviço de publicações está indisponível no momento. Tente novamente em instantes.</p>
					<a class="retry" href={retryHref}>Tentar novamente</a>
				</section>
			{:else}
				<div id="feed-results" class="results" class:busy={isBusy} aria-live="polite" aria-busy={isBusy}>
					{#if posts.length === 0}
						<section class="state">
							<h2>Nada por aqui ainda</h2>
							<p>
								{activeFilter
									? `Nenhuma publicação encontrada para o filtro “${activeFilter.label}”.`
									: 'Ainda não há publicações na Comunidade. Seja a primeira pessoa a compartilhar algo.'}
							</p>
						</section>
					{:else}
						<div class="feed">
							{#each posts as post (post.id)}
								<PostCard
									{post}
									{authenticatedUser}
									pending={pendingPosts[post.id] === true}
									onToggleLike={() => toggleLike(post)}
									onToggleSave={() => toggleSave(post)}
									onCommentsChanged={(delta) => bumpComments(post.id, delta)}
									errorMessage={postErrors[post.id] ?? ''}
								/>
							{/each}
						</div>
					{/if}
				</div>

				{#if loadMoreError}
					<p class="inline-error" role="alert">{loadMoreError}</p>
				{/if}

				{#if hasMore && cursor}
					<form method="POST" action="?/more" use:enhance={loadMore} class="more-form">
						<input type="hidden" name="cursor" value={cursor} />
						<input type="hidden" name="post_type" value={data.activePostType ?? ''} />
						<button
							type="submit"
							disabled={loadingMore}
							aria-controls="feed-results"
							aria-busy={loadingMore}
						>
							{loadingMore ? 'Carregando…' : 'Carregar mais'}
						</button>
					</form>
				{/if}
			{/if}
		</div>
		<aside>
			<h2>Seus projetos</h2>
			{#each data.projects as projeto (projeto.id)}
				<a href={'/projetos/' + encodeURIComponent(projeto.id)}>{projeto.title}</a>
			{/each}
			<a href="/projetos">Ver todos os meus projetos →</a>
		</aside>
	</div>
</main>

<style>
	.community-page {
		min-height: calc(100vh - 4.4rem);
		box-sizing: border-box;
		max-width: 80rem;
		margin: 0 auto;
		padding: 1.5rem;
		color: var(--foreground);
	}

	.hero {
		margin: 0 0 1.5rem;
	}

	.colunas { display:grid; gap:1.5rem; }
	.principal { min-width:0; }
	aside { align-self:start; display:grid; gap:.75rem; padding:1.25rem; border:1px solid var(--border); border-radius:1rem; background:var(--card); }
	@media (min-width:64rem) {
		.colunas { grid-template-columns:minmax(0,1fr) minmax(15rem, 22rem); }
	}

	h1 {
		margin: 0;
		font: 800 1.875rem var(--app-font-display);
		color: var(--accent-strong);
		letter-spacing: -0.05em;
	}

	.hero p {
		margin: 0.5rem 0 0;
		color: var(--muted-foreground);
		line-height: 1.55;
	}

	.filters {
		display: flex;
		max-width: 100%;
		margin: 0 auto 1.5rem;
		gap: 0.45rem;
		overflow-x: auto;
		padding-bottom: 0.25rem;
		scrollbar-width: thin;
	}

	.filters a {
		flex: 0 0 auto;
		border: 1px solid var(--border);
		border-radius: 999px;
		padding: 0.42rem 0.85rem;
		background: var(--secondary);
		color: var(--muted-foreground);
		font-size: 0.74rem;
		font-weight: 700;
		text-decoration: none;
		transition:
			border-color 0.15s,
			color 0.15s,
			background 0.15s;
	}

	.filters a:hover {
		border-color: var(--border-strong);
		color: var(--foreground);
	}

	.filters a.active {
		border-color: var(--accent);
		background: var(--accent-soft);
		color: var(--foreground);
	}

	.results,
	.more-form,
	.inline-error {
		max-width: 100%;
		margin-inline: auto;
	}

	.results {
		transition: opacity 0.15s;
	}

	.results.busy {
		opacity: 0.55;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	.feed {
		display: grid;
		gap: 0.9rem;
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
		background: linear-gradient(135deg, var(--primary), var(--accent));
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

	.more-form button {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.7rem 1.4rem;
		background: var(--accent-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 750 0.82rem var(--app-font-display);
		transition:
			border-color 0.15s,
			background 0.15s;
	}

	.more-form button:hover:not(:disabled) {
		border-color: var(--accent);
		background: var(--accent-soft);
	}

	.more-form button:disabled {
		cursor: wait;
		opacity: 0.65;
	}

	.inline-error {
		margin-top: 1rem;
		color: var(--destructive);
		font-size: 0.82rem;
	}

	@media (max-width: 640px) {
		.community-page {
			padding-inline: 1rem;
		}

		.filters {
			margin-inline: -1rem;
			padding-inline: 1rem;
		}

		.more-form button {
			width: 100%;
		}
	}
</style>
