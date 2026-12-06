<script lang="ts">
	import { authorInitial, formatPostDate, postTypeLabel, type FeedPost } from '#lib/social.ts';

	let { post }: { post: FeedPost } = $props();

	const authorName = $derived(post.author.nome.trim() || post.author.email || 'Alguém');
	const createdLabel = $derived(formatPostDate(post.created_at));
	const cardLabel = $derived(`${authorName}: ${postTypeLabel(post.post_type)}`);
</script>

<article class="post-card" aria-label={cardLabel}>
	<header class="post-head">
		<span class="avatar" aria-hidden="true">{authorInitial(post.author)}</span>
		<div class="author">
			<strong>{authorName}</strong>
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
		<span title="Curtidas" aria-label={`${post.likes_count} curtidas`}>♥ {post.likes_count}</span>
		<span title="Comentários" aria-label={`${post.comments_count} comentários`}
			>💬 {post.comments_count}</span
		>
		{#if post.is_edited}<span class="edited">editado</span>{/if}
	</footer>
</article>

<style>
	.post-card {
		display: flex;
		flex-direction: column;
		gap: 0.8rem;
		padding: 1.2rem;
		border: 1px solid #252b4e;
		border-radius: 1rem;
		background: linear-gradient(145deg, #14182f, #0e1124);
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
		border-radius: 50%;
		background: #7351ed;
		color: #fff;
		font: 800 0.95rem var(--app-font-display);
	}

	.author {
		display: flex;
		min-width: 0;
		flex-direction: column;
		gap: 0.15rem;
	}

	.author strong {
		overflow: hidden;
		color: #edf0fa;
		font: 750 0.92rem var(--app-font-display);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.meta {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		color: #8490ad;
		font-size: 0.72rem;
	}

	.system {
		border: 1px solid #30375e;
		border-radius: 999px;
		padding: 0.05rem 0.4rem;
		color: #9aa5c4;
		font-size: 0.62rem;
		font-weight: 700;
		text-transform: uppercase;
	}

	.type {
		margin-left: auto;
		flex: 0 0 auto;
		border: 1px solid #3a2f72;
		border-radius: 999px;
		padding: 0.22rem 0.6rem;
		background: #1c1840;
		color: #b9a6ff;
		font-size: 0.66rem;
		font-weight: 750;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.content {
		margin: 0;
		color: #d8deee;
		font-size: 0.9rem;
		line-height: 1.6;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}

	.project {
		margin: 0;
		color: #8490ad;
		font-size: 0.78rem;
	}

	.project strong {
		color: #b9a6ff;
	}

	.engagement {
		display: flex;
		align-items: center;
		gap: 1rem;
		border-top: 1px solid #232845;
		padding-top: 0.7rem;
		color: #8490ad;
		font-size: 0.76rem;
	}

	.edited {
		margin-left: auto;
		color: #66718c;
		font-size: 0.68rem;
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
