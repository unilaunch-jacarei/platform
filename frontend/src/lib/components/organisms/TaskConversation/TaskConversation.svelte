<script lang="ts">
	import { onMount, tick } from 'svelte';
	import Markdown from '#lib/components/atoms/Markdown/Markdown.svelte';
	import OwnBadge from '#lib/components/atoms/OwnBadge/OwnBadge.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import { authorDisplayName, formatPostDate } from '#lib/social.ts';
	import {
		MAX_TASK_COMMENT,
		removeTaskComment,
		replaceTaskComment,
		taskCommentError,
		type TaskComment
	} from '#lib/task-comments.ts';
	import {
		createTaskComment,
		deleteTaskComment,
		fetchTaskComments,
		updateTaskComment
	} from '#lib/task-comments-api.ts';
	import { formatTaskDateTime } from '#lib/task-detail.ts';

	let {
		taskId,
		canWrite,
		canModerate
	}: {
		taskId: string;
		canWrite: boolean;
		canModerate: boolean;
	} = $props();

	let comments = $state<TaskComment[]>([]);
	let status = $state<'loading' | 'ready' | 'error'>('loading');
	let notice = $state('');

	let draft = $state('');
	let submitting = $state(false);
	let composeError = $state('');

	let editingId = $state<string | null>(null);
	let editDraft = $state('');
	let editError = $state('');
	let savingEdit = $state(false);

	let confirmingId = $state<string | null>(null);
	let deletingId = $state<string | null>(null);
	let deleteError = $state('');

	const draftError = $derived(canWrite ? taskCommentError(draft) : null);

	onMount(() => {
		void load();
	});

	async function load() {
		status = 'loading';
		const result = await fetchTaskComments(taskId);
		if (result === null) {
			status = 'error';
			return;
		}
		comments = result;
		status = 'ready';
	}

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (submitting || draftError) return;

		submitting = true;
		composeError = '';
		notice = '';
		const result = await createTaskComment(taskId, draft.trim());
		submitting = false;
		if (!result.ok) {
			composeError = result.error;
			return;
		}

		comments = [...comments, result.comment];
		draft = '';
		notice = 'Comentário enviado.';
	}

	function startEditing(comment: TaskComment) {
		editingId = comment.id;
		editDraft = comment.content;
		editError = '';
		deleteError = '';
		confirmingId = null;
		void tick().then(() => document.getElementById(`task-comment-edit-${comment.id}`)?.focus());
	}

	function cancelEditing(comment: TaskComment) {
		editingId = null;
		editError = '';
		void tick().then(() =>
			document.getElementById(`task-comment-edit-button-${comment.id}`)?.focus()
		);
	}

	async function submitEdit(event: SubmitEvent, comment: TaskComment) {
		event.preventDefault();
		if (savingEdit) return;

		const found = taskCommentError(editDraft);
		if (found) {
			editError = found;
			return;
		}

		savingEdit = true;
		editError = '';
		notice = '';
		const result = await updateTaskComment(taskId, comment.id, editDraft.trim());
		savingEdit = false;
		if (!result.ok) {
			editError = result.error;
			return;
		}

		comments = replaceTaskComment(comments, result.comment);
		editingId = null;
		notice = 'Comentário atualizado.';
	}

	function askDelete(comment: TaskComment) {
		confirmingId = comment.id;
		deleteError = '';
		notice = '';
		editingId = null;
		void tick().then(() =>
			document.getElementById(`task-comment-cancel-delete-${comment.id}`)?.focus()
		);
	}

	function cancelDelete(comment: TaskComment) {
		confirmingId = null;
		void tick().then(() =>
			document.getElementById(`task-comment-delete-button-${comment.id}`)?.focus()
		);
	}

	async function confirmDelete(comment: TaskComment) {
		if (deletingId) return;
		deletingId = comment.id;
		deleteError = '';
		const result = await deleteTaskComment(taskId, comment.id);
		deletingId = null;
		if (!result.ok) {
			deleteError = result.error;
			return;
		}

		comments = removeTaskComment(comments, comment.id);
		confirmingId = null;
		notice = 'Comentário apagado.';
	}

	function authorName(comment: TaskComment) {
		return authorDisplayName(comment.author);
	}

	function editedLabel(comment: TaskComment) {
		const moment = formatTaskDateTime(comment.edited_at);
		return moment ? `editado ${moment}` : 'editado';
	}
</script>

<section class="conversation" aria-labelledby="task-comments-heading">
	<header class="conversation-header">
		<h3 id="task-comments-heading">
			Comentários
			{#if status === 'ready' && comments.length}
				<span class="count" aria-label={`${comments.length} comentários`}>{comments.length}</span>
			{/if}
		</h3>
		{#if !canWrite}
			<p class="readonly-note">Você acompanha esta tarefa em modo de leitura.</p>
		{/if}
	</header>

	{#if notice}
		<p class="conversation-notice" role="status">{notice}</p>
	{/if}

	{#if status === 'loading'}
		<div class="thread-skeleton" aria-hidden="true">
			<span class="skeleton-line short"></span>
			<span class="skeleton-line"></span>
			<span class="skeleton-line medium"></span>
		</div>
		<p class="conversation-status" role="status">Carregando comentários…</p>
	{:else if status === 'error'}
		<div class="conversation-error" role="alert">
			<p>Não foi possível carregar os comentários desta tarefa. Tente de novo em instantes.</p>
			<button type="button" onclick={load}>Tentar novamente</button>
		</div>
	{:else if !comments.length}
		<p class="conversation-empty">
			<strong>Nenhum comentário ainda.</strong>
			{#if canWrite}
				Escreva o primeiro para registrar o combinado da tarefa.
			{:else}
				Quando alguém comentar, a conversa aparece aqui.
			{/if}
		</p>
	{:else}
		<ol class="comment-list">
			{#each comments as comment (comment.id)}
				<li class="comment">
					<span class="comment-avatar" aria-hidden="true">
						<ImagemDePerfil
							nome={comment.author.nome}
							email={comment.author.email}
							imagem={comment.author.imagem}
							tamanho={128}
							classe="h-full w-full"
						/>
					</span>
					<article class="comment-body" aria-labelledby={`task-comment-author-${comment.id}`}>
						<header class="comment-meta">
							<span class="comment-author" id={`task-comment-author-${comment.id}`}>
								{authorName(comment)}
							</span>
							{#if comment.is_own}
								<OwnBadge />
							{/if}
							<time
								class="comment-time"
								datetime={comment.created_at}
								title={formatTaskDateTime(comment.created_at) ?? undefined}
							>
								{formatPostDate(comment.created_at)}
							</time>
							{#if comment.is_edited}
								<span class="comment-edited" title={editedLabel(comment)}>editado</span>
							{/if}
						</header>

						{#if editingId === comment.id}
							<form class="comment-edit" onsubmit={(event) => submitEdit(event, comment)} novalidate>
								<label class="sr-only" for={`task-comment-edit-${comment.id}`}>
									Editar comentário de {authorName(comment)}
								</label>
								<textarea
									id={`task-comment-edit-${comment.id}`}
									bind:value={editDraft}
									rows="4"
									maxlength={MAX_TASK_COMMENT}
									aria-invalid={editError ? 'true' : undefined}
									aria-describedby={editError
										? `task-comment-edit-error-${comment.id}`
										: `task-comment-edit-hint-${comment.id}`}
									oninput={() => (editError = '')}
								></textarea>
								<div class="field-hint" id={`task-comment-edit-hint-${comment.id}`}>
									<span>Markdown: negrito, itálico, listas, código e links.</span>
									<span class="counter">{editDraft.length}/{MAX_TASK_COMMENT}</span>
								</div>
								{#if editError}
									<p class="field-error" id={`task-comment-edit-error-${comment.id}`} role="alert">
										{editError}
									</p>
								{/if}
								<div class="edit-actions">
									<button type="button" class="ghost-button" onclick={() => cancelEditing(comment)}>
										Cancelar
									</button>
									<button type="submit" class="primary-button" disabled={savingEdit}>
										{savingEdit ? 'Salvando…' : 'Salvar comentário'}
									</button>
								</div>
							</form>
						{:else}
							<div class="comment-content">
								{#if comment.content_html}
									<Markdown html={comment.content_html} />
								{:else}
									<p class="plain">{comment.content}</p>
								{/if}
							</div>

							{#if comment.is_own || canModerate}
								<div class="comment-actions">
									{#if comment.is_own}
										<button
											type="button"
											id={`task-comment-edit-button-${comment.id}`}
											class="link-button"
											aria-label={`Editar comentário de ${authorName(comment)}`}
											onclick={() => startEditing(comment)}
										>
											Editar
										</button>
									{/if}
									<button
										type="button"
										id={`task-comment-delete-button-${comment.id}`}
										class="link-button danger"
										aria-label={`Apagar comentário de ${authorName(comment)}`}
										onclick={() => askDelete(comment)}
									>
										Apagar
									</button>
								</div>
							{/if}

							{#if confirmingId === comment.id}
								<div
									class="delete-confirm"
									role="group"
									aria-label={`Confirmar exclusão do comentário de ${authorName(comment)}`}
								>
									<p>Apagar este comentário? A ação não pode ser desfeita.</p>
									<div class="edit-actions">
										<button
											type="button"
											id={`task-comment-cancel-delete-${comment.id}`}
											class="ghost-button"
											onclick={() => cancelDelete(comment)}
										>
											Manter comentário
										</button>
										<button
											type="button"
											class="danger-button"
											disabled={deletingId === comment.id}
											onclick={() => confirmDelete(comment)}
										>
											{deletingId === comment.id ? 'Apagando…' : 'Apagar'}
										</button>
									</div>
								</div>
							{/if}

							{#if deleteError && confirmingId === comment.id}
								<p class="field-error" role="alert">{deleteError}</p>
							{/if}
						{/if}
					</article>
				</li>
			{/each}
		</ol>
	{/if}

	{#if canWrite}
		<form class="composer" onsubmit={submit} novalidate>
			<label class="sr-only" for="task-comment-draft">Escrever comentário</label>
			<textarea
				id="task-comment-draft"
				bind:value={draft}
				rows="3"
				maxlength={MAX_TASK_COMMENT}
				placeholder="Escreva um comentário. Markdown vale aqui."
				aria-invalid={composeError ? 'true' : undefined}
				aria-describedby={composeError ? 'task-comment-error' : 'task-comment-hint'}
				oninput={() => (composeError = '')}
			></textarea>
			<div class="field-hint" id="task-comment-hint">
				<span>**negrito**, *itálico*, listas, `código` e links.</span>
				<span class="counter">{draft.length}/{MAX_TASK_COMMENT}</span>
			</div>
			{#if composeError}
				<p class="field-error" id="task-comment-error" role="alert">{composeError}</p>
			{/if}
			<div class="composer-bar">
				<span class="composer-hint">Enter cria uma linha; envie pelo botão.</span>
				<button
					type="submit"
					class="primary-button"
					disabled={submitting || draft.trim().length === 0}
				>
					{submitting ? 'Enviando…' : 'Comentar'}
				</button>
			</div>
		</form>
	{/if}
</section>

<style>
	.conversation {
		margin-top: 1.5rem;
		padding-top: 1.35rem;
		border-top: 1px solid var(--border);
	}

	.conversation-header {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.35rem 0.9rem;
		margin-bottom: 0.9rem;
	}

	.conversation-header h3 {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
		margin: 0;
		color: var(--foreground);
		font: 700 0.95rem var(--app-font-display);
		letter-spacing: -0.015em;
	}

	.count {
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0 0.45rem;
		background: var(--surface-soft);
		color: var(--muted-foreground);
		font: 700 0.68rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.readonly-note {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.conversation-notice {
		margin: 0 0 0.8rem;
		color: var(--green);
		font: 600 0.76rem var(--app-font-display);
	}

	.comment-list {
		display: grid;
		gap: 1.15rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.comment {
		position: relative;
		display: grid;
		grid-template-columns: 1.7rem minmax(0, 1fr);
		gap: 0.8rem;
	}

	.comment:not(:last-child)::before {
		content: '';
		position: absolute;
		inset: 1.95rem auto -1.15rem 0.845rem;
		width: 1px;
		background: var(--border);
	}

	.comment-avatar {
		display: grid;
		width: 1.7rem;
		height: 1.7rem;
		place-items: center;
		overflow: hidden;
		border: 1px solid var(--border-strong);
		border-radius: 50%;
		background: var(--card);
		color: var(--primary-text);
		font: 800 0.7rem var(--app-font-display);
	}

	.comment-body {
		display: grid;
		gap: 0.3rem;
		min-width: 0;
	}

	.comment-meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.3rem 0.45rem;
	}

	.comment-author {
		color: var(--foreground);
		font: 700 0.8rem var(--app-font-display);
	}

	.comment-time,
	.comment-edited {
		color: var(--muted-foreground);
		font-size: 0.7rem;
	}

	.comment-edited {
		font-style: italic;
	}

	.comment-content {
		color: var(--foreground);
	}

	.comment-content .plain {
		margin: 0;
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}

	.comment-actions {
		display: flex;
		gap: 0.85rem;
		margin-top: 0.1rem;
	}

	.link-button {
		border: 0;
		padding: 0;
		background: none;
		color: var(--primary-text);
		cursor: pointer;
		font: 600 0.72rem var(--app-font-display);
	}

	.link-button:hover {
		color: var(--foreground);
		text-decoration: underline;
		text-underline-offset: 0.15em;
	}

	.link-button.danger {
		color: var(--muted-foreground);
	}

	.link-button.danger:hover {
		color: var(--destructive);
	}

	.comment-edit,
	.delete-confirm {
		display: grid;
		gap: 0.5rem;
	}

	.comment-edit textarea,
	.composer textarea {
		width: 100%;
		box-sizing: border-box;
		border: 1px solid var(--border);
		border-radius: 0.7rem;
		padding: 0.55rem 0.7rem;
		background: var(--card);
		color: var(--foreground);
		font: 500 0.82rem/1.6 var(--app-font-body);
		outline: none;
		resize: vertical;
		transition: border-color 0.15s, box-shadow 0.15s;
	}

	.comment-edit textarea {
		min-height: 5.5rem;
	}

	.comment-edit textarea:focus-visible,
	.composer textarea:focus-visible {
		border-color: var(--primary);
		box-shadow: 0 0 0 3px rgba(120, 89, 255, 0.25);
	}

	.comment-edit textarea[aria-invalid='true'],
	.composer textarea[aria-invalid='true'] {
		border-color: var(--destructive);
	}

	.field-hint {
		display: flex;
		justify-content: space-between;
		gap: 0.9rem;
		color: var(--muted-foreground);
		font-size: 0.68rem;
	}

	.field-hint .counter {
		font-variant-numeric: tabular-nums;
	}

	.field-error {
		margin: 0;
		color: var(--destructive);
		font-size: 0.73rem;
	}

	.edit-actions {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 0.5rem;
	}

	.ghost-button,
	.primary-button,
	.danger-button {
		border: 1px solid transparent;
		border-radius: 2rem;
		padding: 0.34rem 0.85rem;
		cursor: pointer;
		font: 700 0.75rem var(--app-font-display);
		transition: background 0.15s, border-color 0.15s, color 0.15s;
	}

	.ghost-button {
		border-color: var(--border-strong);
		background: transparent;
		color: var(--primary-text);
	}

	.ghost-button:hover {
		background: var(--surface-soft);
	}

	.primary-button {
		background: var(--primary);
		color: var(--primary-foreground);
	}

	.primary-button:hover:not(:disabled) {
		background: color-mix(in srgb, var(--primary) 86%, white);
	}

	.danger-button {
		background: var(--destructive);
		color: var(--primary-foreground);
	}

	.danger-button:hover:not(:disabled) {
		background: color-mix(in srgb, var(--destructive) 84%, white);
	}

	.ghost-button:disabled,
	.primary-button:disabled,
	.danger-button:disabled {
		cursor: progress;
		opacity: 0.6;
	}

	.link-button:focus-visible,
	.ghost-button:focus-visible,
	.primary-button:focus-visible,
	.danger-button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.delete-confirm {
		border: 1px solid color-mix(in srgb, var(--destructive) 35%, transparent);
		border-radius: 0.7rem;
		padding: 0.6rem 0.75rem;
		background: color-mix(in srgb, var(--destructive) 10%, transparent);
	}

	.delete-confirm p {
		margin: 0;
		color: var(--foreground);
		font-size: 0.78rem;
	}

	.composer {
		display: grid;
		gap: 0.5rem;
		margin-top: 1.25rem;
		border: 1px solid var(--border);
		border-radius: 0.9rem;
		padding: 0.75rem 0.8rem 0.65rem;
		background: var(--surface-soft);
	}

	.composer textarea {
		min-height: 4.5rem;
	}

	.composer-bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem 0.9rem;
	}

	.composer-hint {
		color: var(--muted-foreground);
		font-size: 0.68rem;
	}

	.conversation-empty {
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

	.conversation-empty strong {
		color: var(--foreground);
		font: 700 0.84rem var(--app-font-display);
	}

	.conversation-status {
		margin: 0.7rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.conversation-error {
		display: grid;
		gap: 0.7rem;
		justify-items: start;
		margin-top: 0.4rem;
	}

	.conversation-error p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.conversation-error button {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.45rem 0.85rem;
		background: var(--surface-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 700 0.76rem var(--app-font-display);
	}

	.conversation-error button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.thread-skeleton {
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
