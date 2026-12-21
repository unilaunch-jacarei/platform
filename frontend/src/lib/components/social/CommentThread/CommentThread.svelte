<script lang="ts">
  import { onMount } from "svelte";
  import { enhance, type SubmitFunction } from "$app/forms";
  import Icon from "../../atoms/Icon/Icon.svelte";
  import Avatar from "../Avatar/Avatar.svelte";
  import Chip from "../Chip/Chip.svelte";
  import ConfirmDialog from "../ConfirmDialog/ConfirmDialog.svelte";
  import ProfileHoverCard from "../ProfileHoverCard/ProfileHoverCard.svelte";
  import { papelContaLabel } from "#lib/papel-conta.ts";
  import { formatDateTime, formatRelativeTime } from "#lib/formatters.ts";
  import {
    MAX_SOCIAL_CONTENT,
    buildCommentTree,
    parseSocialComment,
    parseSocialComments,
    removeCommentSubtree,
    socialCharCount,
    validateCommentContent,
    type SocialComment,
    type SocialCommentNode
  } from "#lib/social.ts";

  type CommentThreadProps = {
    postId: string;
    now: number;
    onCountChange?: (count: number) => void;
  };

  let { postId, now, onCountChange }: CommentThreadProps = $props();

  const uid = $props.id();
  const rootTextareaId = `${uid}-root`;
  const rootCounterId = `${uid}-root-counter`;

  let comments = $state<SocialComment[]>([]);
  let loading = $state(true);
  let loaded = $state(false);
  let loadError = $state<string | null>(null);

  let rootContent = $state("");
  let rootError = $state<string | null>(null);
  let rootSubmitting = $state(false);

  let replyingTo = $state<string | null>(null);
  let replyContent = $state("");
  let replyError = $state<string | null>(null);
  let replySubmitting = $state(false);

  let actionError = $state<string | null>(null);
  let pendingDeleteId = $state<string | null>(null);
  let deleteOpen = $state(false);
  let deleting = $state(false);
  let deleteForm = $state<HTMLFormElement | null>(null);

  let tree = $derived(buildCommentTree(comments));
  let rootCount = $derived(socialCharCount(rootContent));
  let replyCount = $derived(socialCharCount(replyContent));
  let rootOver = $derived(rootCount > MAX_SOCIAL_CONTENT);
  let replyOver = $derived(replyCount > MAX_SOCIAL_CONTENT);

  function emitCount() {
    onCountChange?.(comments.length);
  }

  async function loadComments() {
    loading = true;
    loadError = null;
    try {
      const response = await fetch(
        `/api/social/${encodeURIComponent(postId)}/comments`,
        { headers: { accept: "application/json" } }
      );
      if (!response.ok) {
        loadError = "Não foi possível carregar os comentários.";
        return;
      }
      const payload = await response.json().catch(() => null);
      const parsed = parseSocialComments(payload);
      if (!parsed) {
        loadError = "Resposta inesperada ao carregar os comentários.";
        return;
      }
      comments = parsed;
      emitCount();
    } catch {
      loadError = "Não foi possível carregar os comentários.";
    } finally {
      loading = false;
      loaded = true;
    }
  }

  onMount(() => {
    void loadComments();
  });

  function profileHref(comment: SocialComment): string {
    return `/pessoas/${encodeURIComponent(comment.author.id)}`;
  }

  function authorName(comment: SocialComment): string {
    return comment.author.nome?.trim() || "Participante";
  }

  function roleLabel(comment: SocialComment): string | null {
    return comment.author.papelConta
      ? papelContaLabel(comment.author.papelConta)
      : null;
  }

  function toggleReply(commentId: string) {
    if (replyingTo === commentId) {
      replyingTo = null;
      replyContent = "";
      replyError = null;
      return;
    }
    replyingTo = commentId;
    replyContent = "";
    replyError = null;
  }

  function applyCommentResult(result: {
    type: string;
    data?: Record<string, unknown>;
  }): SocialComment | null {
    if (result.type !== "success") return null;
    return parseSocialComment(result.data?.comment);
  }

  const rootEnhance: SubmitFunction = ({ cancel }) => {
    const validation = validateCommentContent(rootContent);
    if (!validation.ok) {
      rootError = validation.error;
      cancel();
      return;
    }
    rootError = null;
    actionError = null;
    rootSubmitting = true;
    return async ({ result, update }) => {
      rootSubmitting = false;
      if (result.type === "success") {
        const comment = applyCommentResult(result);
        if (comment) {
          comments = [...comments, comment];
          emitCount();
        }
        rootContent = "";
        await update({ reset: false });
        return;
      }
      if (result.type === "failure") {
        const message = result.data?.error;
        rootError =
          typeof message === "string"
            ? message
            : "Não foi possível enviar o comentário.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        rootError = "Não foi possível enviar o comentário.";
      }
    };
  };

  const replyEnhance: SubmitFunction = ({ cancel }) => {
    const validation = validateCommentContent(replyContent);
    if (!validation.ok) {
      replyError = validation.error;
      cancel();
      return;
    }
    replyError = null;
    actionError = null;
    replySubmitting = true;
    return async ({ result, update }) => {
      replySubmitting = false;
      if (result.type === "success") {
        const comment = applyCommentResult(result);
        if (comment) {
          comments = [...comments, comment];
          emitCount();
        }
        replyingTo = null;
        replyContent = "";
        replyError = null;
        await update({ reset: false });
        return;
      }
      if (result.type === "failure") {
        const message = result.data?.error;
        replyError =
          typeof message === "string"
            ? message
            : "Não foi possível enviar a resposta.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        replyError = "Não foi possível enviar a resposta.";
      }
    };
  };

  function askDelete(comment: SocialComment) {
    pendingDeleteId = comment.id;
    actionError = null;
    deleteOpen = true;
  }

  async function confirmDelete() {
    if (!pendingDeleteId || !deleteForm) return;
    deleting = true;
    deleteForm.requestSubmit();
  }

  const deleteEnhance: SubmitFunction = () => {
    deleting = true;
    actionError = null;
    return async ({ result, update }) => {
      deleting = false;
      deleteOpen = false;
      if (result.type === "success") {
        const id = pendingDeleteId;
        if (id) {
          comments = removeCommentSubtree(comments, id);
          emitCount();
        }
        pendingDeleteId = null;
        await update({ reset: false });
        return;
      }
      pendingDeleteId = null;
      if (result.type === "failure") {
        const message = result.data?.error;
        actionError =
          typeof message === "string"
            ? message
            : "Não foi possível excluir o comentário.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        actionError = "Não foi possível excluir o comentário.";
      }
    };
  };
</script>

{#snippet renderComment(node: SocialCommentNode, depth: number)}
  {@const comment = node.comment}
  <li class="comment" class:nested={depth > 0}>
    <div class="comment-row">
      <ProfileHoverCard usuarioId={comment.author.id} nome={authorName(comment)}>
        <a
          class="avatar-link"
          href={profileHref(comment)}
          aria-label={`Ver perfil de ${authorName(comment)}`}
        >
          <Avatar name={authorName(comment)} size="sm" decorative />
        </a>
      </ProfileHoverCard>

      <div class="comment-body">
        <header class="comment-header">
          <ProfileHoverCard usuarioId={comment.author.id} nome={authorName(comment)}>
            <a class="comment-author" href={profileHref(comment)}>
              {authorName(comment)}
            </a>
          </ProfileHoverCard>
          {#if roleLabel(comment)}
            <Chip tone="neutral" class="role-chip">{roleLabel(comment)}</Chip>
          {/if}
          <span class="dot" aria-hidden="true">·</span>
          <time
            class="time"
            datetime={comment.createdAt}
            title={formatDateTime(comment.createdAt)}
          >
            {formatRelativeTime(comment.createdAt, now)}
          </time>
        </header>

        <p class="comment-content">{comment.content}</p>

        <div class="comment-actions">
          <button
            type="button"
            class="comment-action"
            aria-expanded={replyingTo === comment.id}
            onclick={() => toggleReply(comment.id)}
          >
            <Icon name="message" size={13} />
            <span>Responder</span>
          </button>

          {#if comment.canDelete}
            <button
              type="button"
              class="comment-action danger"
              aria-label="Excluir comentário"
              title="Excluir comentário"
              onclick={() => askDelete(comment)}
            >
              <Icon name="trash" size={13} />
              <span>Excluir</span>
            </button>
          {/if}
        </div>

        {#if replyingTo === comment.id}
          <form
            class="comment-form reply-form"
            method="POST"
            action="?/comentar"
            use:enhance={replyEnhance}
          >
            <input type="hidden" name="post_id" value={postId} />
            <input type="hidden" name="parent_id" value={comment.id} />
            <label class="sr-only" for={`${uid}-reply-${comment.id}`}>
              Responder a {authorName(comment)}
            </label>
            <textarea
              id={`${uid}-reply-${comment.id}`}
              name="content"
              bind:value={replyContent}
              rows="2"
              maxlength={MAX_SOCIAL_CONTENT}
              placeholder={`Responder a ${authorName(comment)}…`}
            ></textarea>
            <div class="form-footer">
              <span
                class="counter tabular-nums"
                class:over={replyOver}
                aria-live="polite"
              >
                {replyCount}/{MAX_SOCIAL_CONTENT}
              </span>
              {#if replyError}
                <p class="form-error" role="alert">{replyError}</p>
              {/if}
              <button
                type="submit"
                class="btn primary"
                disabled={replySubmitting ||
                  replyContent.trim().length === 0 ||
                  replyOver}
              >
                {replySubmitting ? "Enviando…" : "Responder"}
              </button>
            </div>
          </form>
        {/if}

        {#if node.replies.length > 0}
          <ul class="replies">
            {#each node.replies as child (child.comment.id)}
              {@render renderComment(child, depth + 1)}
            {/each}
          </ul>
        {/if}
      </div>
    </div>
  </li>
{/snippet}

<section class="comment-thread" aria-label="Comentários da publicação">
  {#if loading}
    <p class="thread-status" role="status">Carregando comentários…</p>
  {:else if loadError}
    <div class="thread-load-error" role="alert">
      <span>{loadError}</span>
      <button type="button" class="retry-btn" onclick={() => void loadComments()}>
        Tentar novamente
      </button>
    </div>
  {:else}
    {#if loaded && comments.length === 0}
      <p class="thread-empty">
        Nenhum comentário ainda. Seja a primeira pessoa a responder.
      </p>
    {:else if tree.length > 0}
      <ul class="comment-list">
        {#each tree as node (node.comment.id)}
          {@render renderComment(node, 0)}
        {/each}
      </ul>
    {/if}

    {#if actionError}
      <p class="thread-action-error" role="alert">{actionError}</p>
    {/if}

    <form
      class="comment-form root-form"
      method="POST"
      action="?/comentar"
      use:enhance={rootEnhance}
    >
      <input type="hidden" name="post_id" value={postId} />
      <label class="sr-only" for={rootTextareaId}>Escreva um comentário</label>
      <textarea
        id={rootTextareaId}
        name="content"
        bind:value={rootContent}
        rows="2"
        maxlength={MAX_SOCIAL_CONTENT}
        placeholder="Escreva um comentário…"
        aria-describedby={rootCounterId}
      ></textarea>
      <div class="form-footer">
        <span
          id={rootCounterId}
          class="counter tabular-nums"
          class:over={rootOver}
          aria-live="polite"
        >
          {rootCount}/{MAX_SOCIAL_CONTENT}
        </span>
        {#if rootError}
          <p class="form-error" role="alert">{rootError}</p>
        {/if}
        <button
          type="submit"
          class="btn primary"
          disabled={rootSubmitting ||
            rootContent.trim().length === 0 ||
            rootOver}
        >
          {rootSubmitting ? "Enviando…" : "Comentar"}
        </button>
      </div>
    </form>
  {/if}

  <form
    bind:this={deleteForm}
    method="POST"
    action="?/excluir_comentario"
    use:enhance={deleteEnhance}
    class="hidden-form"
    aria-hidden="true"
    tabindex="-1"
  >
    <input type="hidden" name="comment_id" value={pendingDeleteId ?? ""} />
    <input type="hidden" name="post_id" value={postId} />
  </form>

  <ConfirmDialog
    bind:open={deleteOpen}
    title="Excluir comentário?"
    description="Este comentário e as respostas abaixo dele serão removidos permanentemente."
    confirmLabel={deleting ? "Excluindo…" : "Excluir comentário"}
    cancelLabel="Cancelar"
    variant="destructive"
    busy={deleting}
    onConfirm={confirmDelete}
  />
</section>



<style>
  .comment-thread {
    margin-top: 0.6rem;
    padding-top: 0.6rem;
    border-top: 1px solid var(--divider-hairline);
    display: grid;
    gap: 0.55rem;
  }

  .thread-status,
  .thread-empty {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.45;
  }

  .thread-load-error,
  .thread-action-error {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin: 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
  }

  .retry-btn {
    border: 1px solid var(--border-default);
    border-radius: 999px;
    padding: 0.18rem 0.6rem;
    background: var(--surface-soft);
    color: var(--text-body);
    font: 600 var(--text-size-xs) / 1.2 var(--app-font-body);
    cursor: pointer;
  }

  .retry-btn:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .retry-btn:focus-visible,
  .comment-action:focus-visible,
  .btn:focus-visible,
  .avatar-link:focus-visible,
  .comment-author:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .comment-list,
  .replies {
    list-style: none;
    margin: 0;
    padding: 0;
  }

  .comment-list {
    display: grid;
    gap: 0.65rem;
  }

  .replies {
    margin-top: 0.45rem;
    padding-left: 0.75rem;
    border-left: 1px solid var(--divider-hairline);
    display: grid;
    gap: 0.55rem;
  }

  .comment-row {
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
  }

  .avatar-link {
    display: inline-flex;
    border-radius: 50%;
    text-decoration: none;
    flex: 0 0 auto;
  }

  .comment-body {
    min-width: 0;
    flex: 1 1 auto;
    display: grid;
    gap: 0.25rem;
  }

  .comment-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.25rem 0.4rem;
  }

  .comment-author {
    color: var(--text-strong);
    font: 700 var(--text-size-xs) / 1.3 var(--app-font-display);
    text-decoration: none;
  }

  .comment-author:hover {
    text-decoration: underline;
    text-underline-offset: 2px;
  }

  .comment-header :global(.role-chip) {
    padding: 0.08rem 0.42rem;
    font-size: 0.65rem;
  }

  .dot {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .time {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
    white-space: nowrap;
  }

  .comment-content {
    margin: 0;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    line-height: var(--leading-body);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .comment-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem 0.75rem;
  }

  .comment-action {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    border: 0;
    border-radius: var(--app-radius-sm);
    padding: 0.14rem 0.25rem;
    background: transparent;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) / 1.3 var(--app-font-body);
    cursor: pointer;
    transition:
      color 0.14s ease,
      background-color 0.14s ease;
  }

  .comment-action:hover {
    color: var(--social-accent);
    background: var(--surface-hover);
  }

  .comment-action.danger:hover {
    color: var(--state-danger);
  }

  .comment-form {
    display: grid;
    gap: 0.4rem;
  }

  .root-form {
    padding-top: 0.4rem;
  }

  .reply-form {
    margin-top: 0.35rem;
  }

  textarea {
    width: 100%;
    min-height: 3.1rem;
    resize: vertical;
    padding: 0.5rem 0.65rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: var(--surface-input);
    color: var(--text-strong);
    font: 400 var(--text-size-sm) / 1.5 var(--app-font-body);
  }

  textarea::placeholder {
    color: var(--text-subtle);
  }

  textarea:focus-visible {
    outline: none;
    border-color: var(--brand);
    box-shadow: var(--focus-ring);
  }

  .form-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-end;
    gap: 0.4rem 0.6rem;
  }

  .counter {
    margin-right: auto;
    color: var(--text-subtle);
    font: 600 var(--text-size-xs) / 1 var(--app-font-mono);
  }

  .counter.over {
    color: var(--state-danger);
  }

  .form-error {
    margin: 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 1.95rem;
    padding: 0.32rem 0.85rem;
    border-radius: 999px;
    border: 1px solid transparent;
    font: 700 var(--text-size-xs) / 1 var(--app-font-display);
    cursor: pointer;
    transition:
      background-color 0.14s ease,
      border-color 0.14s ease,
      opacity 0.14s ease;
  }

  .btn.primary {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-fg);
  }

  .btn.primary:hover:not(:disabled) {
    background: var(--brand-strong);
    border-color: var(--brand-strong);
  }

  .btn:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }

  .hidden-form {
    display: none;
  }

  @media (prefers-reduced-motion: reduce) {
    .comment-action,
    .btn {
      transition: none;
    }
  }
</style>
