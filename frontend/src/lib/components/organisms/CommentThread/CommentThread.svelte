<script lang="ts">
	import { onMount } from 'svelte';
	import {
		authorDisplayName,
		commentContentError,
		createOptimisticComment,
		formatPostDate,
		MAX_COMMENT_CONTENT,
		type AuthorIdentity,
		type CommentItem
	} from '#lib/social.ts';
	import {
		createComment,
		createReply,
		fetchComments,
		setCommentLiked
	} from '#lib/social-api.ts';
	import OwnBadge from '#lib/components/atoms/OwnBadge/OwnBadge.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';

	let {
		postId,
		authenticatedUser,
		onCommentsChanged
	}: {
		postId: string;
		authenticatedUser: AuthorIdentity;
		onCommentsChanged: (delta: number) => void;
	} = $props();

	let comments = $state<CommentItem[]>([]);
	let cursor = $state<string | null>(null);
	let hasMore = $state(false);
	let loading = $state(true);
	let loadingMore = $state(false);
	let error = $state('');

	let draft = $state('');
	let submitting = $state(false);

	let replyTo = $state<string | null>(null);
	let replyDraft = $state('');
	let replySubmitting = $state(false);
	let replyError = $state('');

	let pendingLikes = $state<Record<string, boolean>>({});

	const draftError = $derived(commentContentError(draft));
	const replyDraftError = $derived(commentContentError(replyDraft));

	onMount(() => {
		void loadFirstPage();
	});

	async function loadFirstPage() {
		loading = true;
		error = '';
		const page = await fetchComments(postId);
		loading = false;
		if (!page) {
			error = 'Não foi possível carregar os comentários.';
			return;
		}
		comments = page.items;
		cursor = page.next_cursor;
		hasMore = page.has_more;
	}

	async function loadMore() {
		if (loadingMore || !cursor) return;
		loadingMore = true;
		const page = await fetchComments(postId, cursor);
		loadingMore = false;
		if (!page) {
			error = 'Não foi possível carregar mais comentários.';
			return;
		}
		comments = [...comments, ...page.items];
		cursor = page.next_cursor;
		hasMore = page.has_more;
	}

	function isPending(comment: CommentItem): boolean {
		return comment.id.startsWith('pending-');
	}

	function applyComment(id: string, update: (comment: CommentItem) => CommentItem) {
		comments = comments.map((comment) => {
			if (comment.id === id) return update(comment);
			if (comment.replies.some((reply) => reply.id === id)) {
				return {
					...comment,
					replies: comment.replies.map((reply) => (reply.id === id ? update(reply) : reply))
				};
			}
			return comment;
		});
	}

	function optimisticComment(parentId: string | null, content: string): CommentItem {
		return createOptimisticComment({
			id: `pending-${crypto.randomUUID()}`,
			postId,
			parentId,
			content,
			author: authenticatedUser,
			createdAt: new Date().toISOString()
		});
	}

	async function submitComment(event: SubmitEvent) {
		event.preventDefault();
		if (submitting || draftError) return;

		const content = draft.trim();
		if (!content) return;

		submitting = true;
		error = '';
		const optimistic = optimisticComment(null, content);
		comments = [...comments, optimistic];
		onCommentsChanged(1);

		const created = await createComment(postId, content);
		submitting = false;
		if (!created) {
			comments = comments.filter((comment) => comment.id !== optimistic.id);
			onCommentsChanged(-1);
			error = 'Não foi possível publicar o comentário. Tente novamente.';
			return;
		}
		comments = comments.map((comment) => (comment.id === optimistic.id ? created : comment));
		if (draft.trim() === content) draft = '';
	}

	async function submitReply(commentId: string, event: SubmitEvent) {
		event.preventDefault();
		if (replySubmitting || replyDraftError) return;

		const content = replyDraft.trim();
		if (!content) return;

		replySubmitting = true;
		replyError = '';
		const optimistic = optimisticComment(commentId, content);
		comments = comments.map((comment) =>
			comment.id === commentId
				? { ...comment, replies: [...comment.replies, optimistic] }
				: comment
		);
		onCommentsChanged(1);

		const created = await createReply(postId, commentId, content);
		replySubmitting = false;
		if (!created) {
			comments = comments.map((comment) =>
				comment.id === commentId
					? {
							...comment,
							replies: comment.replies.filter((reply) => reply.id !== optimistic.id)
						}
					: comment
			);
			onCommentsChanged(-1);
			replyError = 'Não foi possível responder. Tente novamente.';
			return;
		}
		comments = comments.map((comment) =>
			comment.id === commentId
				? {
						...comment,
						replies: comment.replies.map((reply) =>
							reply.id === optimistic.id ? created : reply
						)
					}
				: comment
		);
		if (replyDraft.trim() === content) replyDraft = '';
		replyTo = null;
	}

	async function toggleCommentLike(comment: CommentItem) {
		if (isPending(comment) || pendingLikes[comment.id]) return;

		const wasLiked = comment.liked;
		pendingLikes = { ...pendingLikes, [comment.id]: true };
		applyComment(comment.id, (current) => ({
			...current,
			liked: !wasLiked,
			likes_count: Math.max(0, current.likes_count + (wasLiked ? -1 : 1))
		}));

		const updated = await setCommentLiked(comment.id, wasLiked);
		pendingLikes = { ...pendingLikes, [comment.id]: false };
		if (!updated) {
			applyComment(comment.id, (current) => ({
				...current,
				liked: wasLiked,
				likes_count: Math.max(0, current.likes_count + (wasLiked ? 1 : -1))
			}));
			return;
		}
		applyComment(comment.id, (current) => ({
			...current,
			liked: updated.liked,
			likes_count: updated.likes_count
		}));
	}

	function toggleReply(commentId: string) {
		replyTo = replyTo === commentId ? null : commentId;
		replyDraft = '';
		replyError = '';
	}
</script>

<section class="thread" aria-label="Comentários da publicação">
	{#if loading}
		<p class="thread-state">Carregando comentários…</p>
	{:else}
		{#if error}
			<p class="thread-error" role="alert">{error}</p>
		{/if}

		{#if comments.length === 0 && !error}
			<p class="thread-state">Seja a primeira pessoa a comentar.</p>
		{:else if comments.length > 0}
			<ul class="comments">
				{#each comments as comment (comment.id)}
					<li class="comment">
						<div class="comment-body">
							<span class="avatar" aria-hidden="true">
									<ImagemDePerfil
										nome={comment.author.nome}
										email={comment.author.email}
										imagem={comment.author.imagem}
										tamanho={128}
										classe="h-full w-full"
									/>
							</span>
							<div class="comment-main">
								<header class="comment-head">
									<strong>{authorDisplayName(comment.author)}</strong>
									{#if comment.is_own}<OwnBadge />{/if}
									<time datetime={comment.created_at}>{formatPostDate(comment.created_at)}</time>
								</header>
								<p class="comment-content">{comment.content}</p>
								<div class="comment-actions">
									<button
										type="button"
										class="like"
										class:active={comment.liked}
										disabled={pendingLikes[comment.id] === true || isPending(comment)}
										aria-pressed={comment.liked}
										onclick={() => toggleCommentLike(comment)}
									>
										♥ {comment.likes_count}
									</button>
									<button
										type="button"
										class="reply"
										disabled={isPending(comment)}
										onclick={() => toggleReply(comment.id)}
									>
										Responder
									</button>
								</div>

								{#if comment.replies.length > 0}
									<ul class="replies">
										{#each comment.replies as reply (reply.id)}
											<li class="comment reply">
												<div class="comment-body">
													<span class="avatar small" aria-hidden="true">
														<ImagemDePerfil
															nome={reply.author.nome}
															email={reply.author.email}
															imagem={reply.author.imagem}
															tamanho={64}
															classe="h-full w-full"
														/>
													</span>
													<div class="comment-main">
														<header class="comment-head">
															<strong>{authorDisplayName(reply.author)}</strong>
															{#if reply.is_own}<OwnBadge />{/if}
															<time datetime={reply.created_at}>{formatPostDate(reply.created_at)}</time>
														</header>
														<p class="comment-content">{reply.content}</p>
														<div class="comment-actions">
															<button
																type="button"
																class="like"
																class:active={reply.liked}
																disabled={pendingLikes[reply.id] === true || isPending(reply)}
																aria-pressed={reply.liked}
																onclick={() => toggleCommentLike(reply)}
															>
																♥ {reply.likes_count}
															</button>
														</div>
													</div>
												</div>
											</li>
										{/each}
									</ul>
								{/if}

								{#if replyTo === comment.id}
									<form class="reply-form" onsubmit={(event) => submitReply(comment.id, event)}>
										<label class="sr-only" for={`reply-${comment.id}`}>Responder comentário</label>
										<textarea
											id={`reply-${comment.id}`}
											bind:value={replyDraft}
											rows="2"
											maxlength={MAX_COMMENT_CONTENT}
											placeholder="Escreva uma resposta…"
										></textarea>
										{#if replyError}
											<p class="thread-error" role="alert">{replyError}</p>
										{/if}
										<div class="form-actions">
											<button type="button" class="secondary" onclick={() => toggleReply(comment.id)}>
												Cancelar
											</button>
											<button
												type="submit"
												disabled={replySubmitting || replyDraftError !== null}
											>
												{replySubmitting ? 'Enviando…' : 'Responder'}
											</button>
										</div>
									</form>
								{/if}
							</div>
						</div>
					</li>
				{/each}
			</ul>
		{/if}

		{#if hasMore}
			<button type="button" class="load-more" disabled={loadingMore} onclick={loadMore}>
				{loadingMore ? 'Carregando…' : 'Carregar mais comentários'}
			</button>
		{/if}

		<form class="comment-form" onsubmit={submitComment}>
			<label class="sr-only" for={`comment-${postId}`}>Escreva um comentário</label>
			<textarea
				id={`comment-${postId}`}
				bind:value={draft}
				rows="2"
				maxlength={MAX_COMMENT_CONTENT}
				placeholder="Escreva um comentário…"
			></textarea>
			<div class="form-actions">
				<span class="counter">{draft.trim().length}/{MAX_COMMENT_CONTENT}</span>
				<button type="submit" disabled={submitting || draftError !== null}>
					{submitting ? 'Enviando…' : 'Comentar'}
				</button>
			</div>
		</form>
	{/if}
</section>

<style>
	.thread {
		display: grid;
		gap: 0.8rem;
		border-top: 1px solid var(--border);
		padding-top: 0.9rem;
	}

	.thread-state {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.thread-error {
		margin: 0;
		color: var(--destructive);
		font-size: 0.76rem;
	}

	.comments,
	.replies {
		display: grid;
		gap: 0.7rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.replies {
		margin-top: 0.6rem;
		padding-left: 1.5rem;
		border-left: 1px solid var(--border);
	}

	.comment-body {
		display: flex;
		gap: 0.6rem;
	}

	.avatar {
		display: grid;
		width: 2rem;
		height: 2rem;
		flex: 0 0 auto;
		place-items: center;
		overflow: hidden;
		border-radius: 50%;
		background: var(--border-strong);
		color: var(--foreground);
		font: 800 0.75rem var(--app-font-display);
	}

	.avatar.small {
		width: 1.6rem;
		height: 1.6rem;
		font-size: 0.65rem;
	}

	.comment-main {
		min-width: 0;
		flex: 1;
	}

	.comment-head {
		display: flex;
		align-items: baseline;
		gap: 0.45rem;
	}

	.comment-head strong {
		color: var(--foreground);
		font: 700 0.8rem var(--app-font-display);
	}

	.comment-head time {
		color: var(--muted-foreground);
		font-size: 0.68rem;
	}

	.comment-content {
		margin: 0.15rem 0 0;
		color: var(--foreground);
		font-size: 0.82rem;
		line-height: 1.5;
		overflow-wrap: anywhere;
		white-space: pre-wrap;
	}

	.comment-actions {
		display: flex;
		gap: 0.5rem;
		margin-top: 0.25rem;
	}

	.comment-actions button {
		border: 0;
		border-radius: 0.5rem;
		padding: 0.15rem 0.4rem;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font: 700 0.7rem var(--app-font-display);
	}

	.comment-actions button:hover:not(:disabled) {
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.comment-actions .like.active {
		color: var(--destructive);
	}

	.comment-actions button:disabled {
		cursor: wait;
		opacity: 0.6;
	}

	.reply-form,
	.comment-form {
		display: grid;
		gap: 0.5rem;
		margin-top: 0.7rem;
	}

	textarea {
		width: 100%;
		box-sizing: border-box;
		resize: vertical;
		border: 1px solid var(--border);
		border-radius: 0.7rem;
		padding: 0.6rem 0.75rem;
		background: var(--card);
		color: var(--foreground);
		font: 500 0.82rem var(--app-font-display);
		line-height: 1.5;
		outline: none;
	}

	textarea:focus-visible {
		border-color: var(--primary);
		box-shadow: 0 0 0 2px rgba(120, 89, 255, 0.22);
	}

	.form-actions {
		display: flex;
		align-items: center;
		justify-content: flex-end;
		gap: 0.6rem;
	}

	.counter {
		margin-right: auto;
		color: var(--muted-foreground);
		font-size: 0.68rem;
		font-variant-numeric: tabular-nums;
	}

	.form-actions button,
	.load-more {
		border: 1px solid var(--border-strong);
		border-radius: 0.6rem;
		padding: 0.4rem 0.8rem;
		background: var(--card);
		color: var(--foreground);
		cursor: pointer;
		font: 750 0.74rem var(--app-font-display);
	}

	.form-actions button:hover:not(:disabled),
	.load-more:hover:not(:disabled) {
		border-color: var(--primary);
		background: var(--surface-soft);
	}

	.form-actions button:disabled,
	.load-more:disabled {
		cursor: wait;
		opacity: 0.6;
	}

	.form-actions .secondary {
		border-color: var(--border);
		background: transparent;
		color: var(--muted-foreground);
	}

	.load-more {
		justify-self: center;
		background: transparent;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}
</style>
