<script lang="ts">
	import {
		authorDisplayName,
		formatPostDate,
		postTypeLabel,
		type AuthorIdentity,
		type FeedPost
	} from '#lib/social.ts';
	import CommentThread from '#lib/components/organisms/CommentThread/CommentThread.svelte';
	import OwnBadge from '#lib/components/atoms/OwnBadge/OwnBadge.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';

	let {
		post,
		authenticatedUser,
		pending,
		onToggleLike,
		onToggleSave,
		onCommentsChanged,
		errorMessage
	}: {
		post: FeedPost;
		authenticatedUser: AuthorIdentity;
		pending: boolean;
		onToggleLike: () => void;
		onToggleSave: () => void;
		onCommentsChanged: (delta: number) => void;
		errorMessage: string;
	} = $props();

	let commentsOpen = $state(false);
	let commentsMounted = $state(false);

	function toggleComments() {
		commentsOpen = !commentsOpen;
		if (commentsOpen) commentsMounted = true;
	}

	const authorName = $derived(authorDisplayName(post.author));
	const createdLabel = $derived(formatPostDate(post.created_at));
	const cardLabel = $derived(
		`${authorName}${post.is_own ? ', Você' : ''}: ${postTypeLabel(post.post_type)}`
	);
</script>

<article class="post-card" aria-label={cardLabel}>
	<header class="post-head">
		<span class="avatar" aria-hidden="true">
			<ImagemDePerfil
				nome={post.author.nome}
				email={post.author.email}
				imagem={post.author.imagem}
				tamanho={64}
				classe="h-full w-full"
			/>
		</span>
		<div class="author">
			<div class="name-row">
				<strong>{authorName}</strong>
				{#if post.is_own}<OwnBadge />{/if}
			</div>
			<span class="meta">
				<time datetime={post.created_at}>{createdLabel}</time>
				{#if post.author_type === 'system'}<span class="system">Sistema</span>{/if}
			</span>
		</div>
		<span class="type">{postTypeLabel(post.post_type)}</span>
	</header>

	<p class="content">{post.content}</p>

	{#if post.project}
		<p class="project">Projeto: <strong>{post.project.title}</strong></p>
	{/if}

	<footer class="engagement">
		<button
			type="button"
			class="action like"
			class:active={post.liked}
			disabled={pending}
			aria-pressed={post.liked}
			aria-label={post.liked ? `Descurtir (${post.likes_count} curtidas)` : `Curtir (${post.likes_count} curtidas)`}
			onclick={onToggleLike}
		>
			♥ {post.likes_count}
		</button>
		<button
			type="button"
			class="action save"
			class:active={post.saved}
			disabled={pending}
			aria-pressed={post.saved}
			aria-label={post.saved ? 'Remover dos salvos' : 'Salvar publicação'}
			onclick={onToggleSave}
		>
			🔖 {post.saved ? 'Salvo' : 'Salvar'}
		</button>
		<button
			type="button"
			class="action comments"
			class:active={commentsOpen}
			aria-expanded={commentsOpen}
			aria-controls={`comments-${post.id}`}
			onclick={toggleComments}
		>
			💬 {post.comments_count}
		</button>
		{#if post.is_edited}<span class="edited">editado</span>{/if}
	</footer>

	{#if errorMessage}
		<p class="action-error" role="alert">{errorMessage}</p>
	{/if}

	{#if commentsMounted}
		<div id={`comments-${post.id}`} hidden={!commentsOpen}>
			<CommentThread postId={post.id} {authenticatedUser} {onCommentsChanged} />
		</div>
	{/if}
</article>

<style>
	.post-card {
		display: flex;
		flex-direction: column;
		gap: 0.8rem;
		padding: 1.2rem;
		border: 1px solid var(--border);
		border-radius: 0.5rem;
		background: linear-gradient(145deg, var(--card), var(--card));
		color: inherit;
	}

	.post-head {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
	}

	.avatar {
		display: grid;
		width: 2.5rem;
		height: 2.5rem;
		flex: 0 0 auto;
		place-items: center;
		overflow: hidden;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.95rem var(--app-font-display);
	}

	.author {
		display: flex;
		min-width: 0;
		flex-direction: column;
		gap: 0.15rem;
	}

	.name-row {
		display: flex;
		min-width: 0;
		align-items: center;
		gap: 0.4rem;
	}

	.author strong {
		overflow: hidden;
		color: var(--foreground);
		font: 750 0.92rem var(--app-font-display);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.meta {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.system {
		border: 1px solid var(--border);
		border-radius: 999px;
		padding: 0.05rem 0.4rem;
		color: var(--muted-foreground);
		font-size: 0.62rem;
		font-weight: 700;
		text-transform: uppercase;
	}

	.type {
		margin-left: auto;
		flex: 0 0 auto;
		border: 1px solid var(--border-strong);
		border-radius: 999px;
		padding: 0.22rem 0.6rem;
		background: var(--surface-soft);
		color: var(--primary-text);
		font-size: 0.66rem;
		font-weight: 750;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.content {
		margin: 0;
		color: var(--foreground);
		font-size: 0.9rem;
		line-height: 1.6;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}

	.project {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.project strong {
		color: var(--primary-text);
	}

	.engagement {
		display: flex;
		align-items: center;
		gap: 1rem;
		border-top: 1px solid var(--border);
		padding-top: 0.7rem;
		color: var(--muted-foreground);
		font-size: 0.76rem;
	}

	.action {
		display: inline-flex;
		align-items: center;
		border: 0;
		border-radius: 0.55rem;
		padding: 0.2rem 0.45rem;
		background: transparent;
		color: inherit;
		cursor: pointer;
		font: inherit;
		transition:
			background 0.15s,
			color 0.15s;
	}

	.action:hover:not(:disabled) {
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.action.active {
		color: var(--primary-text);
	}

	.action.like.active {
		color: var(--destructive);
	}

	.action:disabled {
		cursor: wait;
		opacity: 0.6;
	}

	.edited {
		margin-left: auto;
		color: var(--muted-foreground);
		font-size: 0.68rem;
	}

	.action-error {
		margin: 0;
		color: var(--destructive);
		font-size: 0.76rem;
	}

	@media (max-width: 480px) {
		.post-card {
			padding: 1rem;
		}

		.type {
			margin-left: 0;
		}
	}
</style>
