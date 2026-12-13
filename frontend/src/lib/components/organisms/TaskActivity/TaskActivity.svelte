<script lang="ts">
	import { onMount } from 'svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import {
		appendTaskActivity,
		type TaskActivityItem
	} from '#lib/task-activity.ts';
	import { fetchTaskActivity } from '#lib/task-activity-api.ts';
	import { authorDisplayName, formatPostDate } from '#lib/social.ts';
	import { formatTaskDateTime } from '#lib/task-detail.ts';

	let { taskId }: { taskId: string } = $props();

	let items = $state<TaskActivityItem[]>([]);
	let status = $state<'loading' | 'ready' | 'error'>('loading');
	let loadError = $state('');
	let nextCursor = $state<string | null>(null);
	let hasMore = $state(false);
	let loadingMore = $state(false);
	let moreError = $state('');

	const listId = $derived(`task-activity-${taskId}`);

	onMount(() => {
		void load();
	});

	async function load() {
		status = 'loading';
		loadError = '';
		moreError = '';
		const result = await fetchTaskActivity(taskId);
		if (!result.ok) {
			loadError = result.error;
			status = 'error';
			return;
		}

		items = result.page.items;
		nextCursor = result.page.next_cursor;
		hasMore = result.page.has_more;
		status = 'ready';
	}

	async function loadMore() {
		if (loadingMore || !nextCursor) return;

		loadingMore = true;
		moreError = '';
		const result = await fetchTaskActivity(taskId, nextCursor);
		loadingMore = false;
		if (!result.ok) {
			moreError = result.error;
			return;
		}

		items = appendTaskActivity(items, result.page.items);
		nextCursor = result.page.next_cursor;
		hasMore = result.page.has_more;
	}

	function actorName(item: TaskActivityItem) {
		return item.actor
			? authorDisplayName(item.actor)
			: 'Pessoa da comunidade';
	}

	function kindLabel(item: TaskActivityItem) {
		return item.kind === 'comment' ? 'Comentário de tarefa' : 'Mudança na tarefa';
	}

	function markerGlyph(item: TaskActivityItem) {
		return item.action === 'CREATED' ? '✚' : '↻';
	}

	function momentLabel(item: TaskActivityItem) {
		return formatTaskDateTime(item.created_at) ?? undefined;
	}
</script>

<section class="activity" aria-labelledby="task-activity-heading">
	<header class="activity-header">
		<h3 id="task-activity-heading">Atividade</h3>
		{#if status === 'ready'}
			<button
				type="button"
				class="refresh"
				onclick={load}
				aria-label="Atualizar a atividade da tarefa"
			>
				Atualizar
			</button>
		{/if}
	</header>

	{#if status === 'loading'}
		<div class="activity-skeleton" aria-hidden="true">
			<span class="skeleton-line short"></span>
			<span class="skeleton-line"></span>
			<span class="skeleton-line medium"></span>
		</div>
		<p class="activity-status" role="status">Carregando a atividade…</p>
	{:else if status === 'error'}
		<div class="activity-error" role="alert">
			<p>{loadError || 'Não foi possível carregar a atividade desta tarefa.'}</p>
			<button type="button" onclick={load}>Tentar novamente</button>
		</div>
	{:else if !items.length}
		<p class="activity-empty">
			<strong>Nada registrado ainda.</strong>
			As mudanças de coluna, responsável, prioridade, prazo, conclusão e os comentários
			aparecem aqui.
		</p>
	{:else}
		<ol id={listId} class="activity-list" role="list" aria-busy={loadingMore}>
			{#each items as item (item.id)}
				<li
					class="entry"
					class:comment={item.kind === 'comment'}
					class:created={item.kind === 'change' && item.action === 'CREATED'}
				>
					<span class="marker" aria-hidden="true">
						{#if item.actor}
							<ImagemDePerfil
								nome={item.actor.nome}
								email={item.actor.email}
								imagem={item.actor.imagem}
								tamanho={64}
								classe="h-full w-full"
							/>
						{:else}
							{markerGlyph(item)}
						{/if}
					</span>
					<div class="entry-body">
						<p class="entry-meta">
							<span class="sr-only">{kindLabel(item)}: </span>
							<span class="entry-actor">{actorName(item)}</span>
							<time datetime={item.created_at} title={momentLabel(item)}>
								{formatPostDate(item.created_at)}
							</time>
						</p>
						<p class="entry-text">{item.description}</p>
					</div>
				</li>
			{/each}
		</ol>

		{#if moreError}
			<p class="more-error" role="alert">{moreError}</p>
		{/if}

		{#if hasMore}
			<button
				type="button"
				class="load-more"
				onclick={loadMore}
				disabled={loadingMore}
				aria-controls={listId}
			>
				{loadingMore ? 'Carregando…' : 'Carregar mais'}
			</button>
		{/if}
	{/if}
</section>

<style>
	.activity {
		margin-top: 1.5rem;
		padding-top: 1.35rem;
		border-top: 1px solid var(--border);
	}

	.activity-header {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.35rem 0.9rem;
		margin-bottom: 0.9rem;
	}

	.activity-header h3 {
		margin: 0;
		color: var(--foreground);
		font: 700 0.95rem var(--app-font-display);
		letter-spacing: -0.015em;
	}

	.refresh {
		border: 0;
		padding: 0;
		background: none;
		color: var(--muted-foreground);
		cursor: pointer;
		font: 600 0.72rem var(--app-font-display);
		text-decoration: underline;
		text-decoration-color: var(--border-strong);
		text-underline-offset: 0.2rem;
	}

	.refresh:hover {
		color: var(--foreground);
	}

	.refresh:focus-visible,
	.load-more:focus-visible,
	.activity-error button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.activity-list {
		display: grid;
		gap: 1.15rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.entry {
		position: relative;
		display: grid;
		grid-template-columns: 1.6rem minmax(0, 1fr);
		gap: 0.75rem;
	}

	.entry:not(:last-child)::before {
		content: '';
		position: absolute;
		inset: 1.85rem auto -1.15rem 0.795rem;
		width: 1px;
		background: var(--border);
	}

	.marker {
		display: grid;
		width: 1.6rem;
		height: 1.6rem;
		place-items: center;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 50%;
		background: var(--card);
		color: var(--muted-foreground);
		font: 700 0.74rem var(--app-font-display);
	}

	.entry.comment .marker {
		border-color: var(--border-strong);
		background: var(--surface-soft);
		color: var(--primary-text);
		font: 800 0.68rem var(--app-font-display);
	}

	.entry.created .marker {
		border-color: var(--border-strong);
		color: var(--green);
	}

	.entry-body {
		display: grid;
		gap: 0.25rem;
		min-width: 0;
	}

	.entry-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.15rem 0.4rem;
		margin: 0;
		font-size: 0.72rem;
	}

	.entry-actor {
		color: var(--foreground);
		font: 700 0.76rem var(--app-font-display);
	}

	.entry-meta time {
		color: var(--muted-foreground);
		font-variant-numeric: tabular-nums;
	}

	.entry-text {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
		line-height: 1.5;
		overflow-wrap: anywhere;
	}

	.entry.comment .entry-text {
		border-left: 2px solid var(--border-strong);
		padding-left: 0.65rem;
		color: var(--foreground);
		font-size: 0.8rem;
	}

	.activity-empty {
		display: grid;
		gap: 0.2rem;
		margin: 0;
		border: 1px dashed var(--border-strong);
		border-radius: 0.9rem;
		padding: 1rem 1.1rem;
		color: var(--muted-foreground);
		font-size: 0.8rem;
		line-height: 1.5;
	}

	.activity-empty strong {
		color: var(--foreground);
		font: 700 0.84rem var(--app-font-display);
	}

	.activity-status {
		margin: 0.7rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.activity-error {
		display: grid;
		gap: 0.7rem;
		justify-items: start;
		margin-top: 0.4rem;
	}

	.activity-error p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.activity-error button,
	.load-more {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.45rem 0.85rem;
		background: var(--surface-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 700 0.76rem var(--app-font-display);
	}

	.load-more {
		justify-self: start;
		margin-top: 1rem;
	}

	.load-more:disabled {
		cursor: progress;
		opacity: 0.7;
	}

	.more-error {
		margin: 0.8rem 0 0;
		color: var(--destructive);
		font-size: 0.76rem;
	}

	.activity-skeleton {
		display: grid;
		gap: 0.6rem;
		margin-top: 0.3rem;
	}

	.skeleton-line {
		display: block;
		width: 100%;
		height: 0.75rem;
		border-radius: 0.4rem;
		background: var(--surface-soft);
		animation: skeleton-pulse 1.4s ease-in-out infinite;
	}

	.skeleton-line.short {
		width: 30%;
	}

	.skeleton-line.medium {
		width: 62%;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	@keyframes skeleton-pulse {
		50% {
			opacity: 0.45;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.skeleton-line {
			animation: none;
		}
	}
</style>
