<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import { enhance, type SubmitFunction } from "$app/forms";
  import Icon from "../../atoms/Icon/Icon.svelte";
  import Avatar from "../Avatar/Avatar.svelte";
  import Chip from "../Chip/Chip.svelte";
  import ConfirmDialog from "../ConfirmDialog/ConfirmDialog.svelte";
  import CommentThread from "../CommentThread/CommentThread.svelte";
  import ProfileHoverCard from "../ProfileHoverCard/ProfileHoverCard.svelte";
  import { papelContaLabel } from "#lib/papel-conta.ts";
  import { formatDateTime, formatRelativeTime } from "#lib/formatters.ts";
  import type { CommentDrafts } from "#lib/comment-drafts.svelte.ts";
  import { postPermalink, type SocialPost } from "#lib/social.ts";

  type PostCardProps = {
    post: SocialPost;
    now: number;
    drafts: CommentDrafts;
    linked?: boolean;
  };

  let { post, now, drafts, linked = false }: PostCardProps = $props();

  function actionHref(action: string): string {
    const suffix = linked ? `&${postPermalink(post.id).slice(2)}` : "";
    return `?/${action}${suffix}`;
  }

  let liked = $state(untrack(() => post.liked));
  let likesCount = $state(untrack(() => post.likesCount));
  let saved = $state(untrack(() => post.saved));
  let savesCount = $state(untrack(() => post.savesCount));
  let commentsCount = $state(untrack(() => post.commentsCount));

  let pendingLike = $state(false);
  let pendingSave = $state(false);
  let threadOpen = $state(false);
  let threadOpened = $state(false);

  let actionError = $state<string | null>(null);
  let shareStatus = $state<string | null>(null);
  let shareTimer: ReturnType<typeof setTimeout> | null = null;

  let deleteOpen = $state(false);
  let deleting = $state(false);
  let deleteForm = $state<HTMLFormElement | null>(null);

  let authorName = $derived(post.author.nome?.trim() || "Participante");
  let profileHref = $derived(`/pessoas/${encodeURIComponent(post.author.id)}`);
  let roleLabel = $derived(
    post.author.papelConta ? papelContaLabel(post.author.papelConta) : null
  );

  $effect(() => {
    if (!pendingLike) {
      liked = post.liked;
      likesCount = post.likesCount;
    }
    if (!pendingSave) {
      saved = post.saved;
      savesCount = post.savesCount;
    }
    commentsCount = post.commentsCount;
  });

  onDestroy(() => {
    if (shareTimer) clearTimeout(shareTimer);
  });

  const likeEnhance: SubmitFunction = ({ cancel }) => {
    if (pendingLike) {
      cancel();
      return;
    }
    const next = !liked;
    actionError = null;
    liked = next;
    likesCount = Math.max(0, likesCount + (next ? 1 : -1));
    pendingLike = true;
    return async ({ result, update }) => {
      if (result.type === "success") {
        try {
          await update({ reset: false, navigate: false });
        } finally {
          pendingLike = false;
        }
        return;
      }
      pendingLike = false;
      if (result.type === "failure") {
        const message = result.data?.error;
        actionError =
          typeof message === "string"
            ? message
            : "Não foi possível atualizar a curtida.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        actionError = "Não foi possível atualizar a curtida.";
      }
    };
  };

  const saveEnhance: SubmitFunction = ({ cancel }) => {
    if (pendingSave) {
      cancel();
      return;
    }
    const next = !saved;
    actionError = null;
    saved = next;
    savesCount = Math.max(0, savesCount + (next ? 1 : -1));
    pendingSave = true;
    return async ({ result, update }) => {
      if (result.type === "success") {
        try {
          await update({ reset: false, navigate: false });
        } finally {
          pendingSave = false;
        }
        return;
      }
      pendingSave = false;
      if (result.type === "failure") {
        const message = result.data?.error;
        actionError =
          typeof message === "string"
            ? message
            : "Não foi possível atualizar o salvamento.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        actionError = "Não foi possível atualizar o salvamento.";
      }
    };
  };

  function askDelete() {
    actionError = null;
    deleteOpen = true;
  }

  async function confirmDelete() {
    if (!deleteForm) return;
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
        await update({ reset: false });
        return;
      }
      if (result.type === "failure") {
        const message = result.data?.error;
        actionError =
          typeof message === "string"
            ? message
            : "Não foi possível excluir a publicação.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        actionError = "Não foi possível excluir a publicação.";
      }
    };
  };

  function legacyCopy(text: string): boolean {
    try {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      const copied = document.execCommand("copy");
      document.body.removeChild(area);
      return copied;
    } catch {
      return false;
    }
  }

  async function sharePost() {
    const url = postPermalink(post.id, window.location.origin);
    let copied = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(url);
        copied = true;
      }
    } catch {
      copied = false;
    }
    if (!copied) copied = legacyCopy(url);
    shareStatus = copied
      ? "Link copiado!"
      : `Não foi possível copiar. Link: ${url}`;
    if (shareTimer) clearTimeout(shareTimer);
    shareTimer = setTimeout(() => {
      shareStatus = null;
      shareTimer = null;
    }, 5000);
  }
</script>

<article class="post-card" id={`post-${post.id}`}>
  <div class="avatar-col">
    <ProfileHoverCard usuarioId={post.author.id} nome={authorName}>
      <a
        class="avatar-link"
        href={profileHref}
        aria-label={`Ver perfil de ${authorName}`}
      >
        <Avatar name={authorName} size="md" decorative />
      </a>
    </ProfileHoverCard>
  </div>

  <div class="post-main">
    <header class="post-header">
      <div class="author-row">
        <ProfileHoverCard usuarioId={post.author.id} nome={authorName}>
          <a class="author-link" href={profileHref}>{authorName}</a>
        </ProfileHoverCard>
        {#if roleLabel}
          <Chip tone="neutral" class="role-chip">{roleLabel}</Chip>
        {/if}
        {#if post.board}
          <a
            class="board-chip"
            href={`/projetos/${encodeURIComponent(post.board.id)}`}
            aria-label={`Projeto ${post.board.title}`}
            title={post.board.title}
          >
            <Icon name="folder" size={13} />
            <span>{post.board.title}</span>
          </a>
        {/if}
        <span class="dot" aria-hidden="true">·</span>
        <time
          class="time"
          datetime={post.createdAt}
          title={formatDateTime(post.createdAt)}
        >
          {formatRelativeTime(post.createdAt, now)}
        </time>
      </div>

      {#if post.canDelete}
        <button
          type="button"
          class="icon-btn"
          aria-label="Excluir publicação"
          title="Excluir publicação"
          onclick={askDelete}
        >
          <Icon name="trash" size={16} />
        </button>
      {/if}
    </header>

    <p class="post-content">{post.content}</p>

    {#if actionError}
      <p class="action-error" role="alert">{actionError}</p>
    {/if}

    <footer class="action-bar" aria-label="Ações da publicação">
      <button
        type="button"
        class="action-btn"
        aria-expanded={threadOpen}
        onclick={() => {
          threadOpen = !threadOpen;
          threadOpened = true;
        }}
      >
        <Icon name="message" size={17} />
        <span>Responder</span>
        <span class="count tabular-nums">{commentsCount}</span>
      </button>

      <form
        method="POST"
        action={actionHref(liked ? "descurtir" : "curtir")}
        use:enhance={likeEnhance}
        class="action-form"
      >
        <input type="hidden" name="post_id" value={post.id} />
        <button
          type="submit"
          class="action-btn like"
          class:active={liked}
          aria-pressed={liked}
          aria-label={liked ? "Remover curtida" : "Curtir"}
          disabled={pendingLike}
        >
          <Icon name={liked ? "heart-filled" : "heart"} size={17} />
          <span>Curtir</span>
          <span class="count tabular-nums">{likesCount}</span>
        </button>
      </form>

      <form
        method="POST"
        action={actionHref(saved ? "remover_salvo" : "salvar")}
        use:enhance={saveEnhance}
        class="action-form"
      >
        <input type="hidden" name="post_id" value={post.id} />
        <button
          type="submit"
          class="action-btn save"
          class:active={saved}
          aria-pressed={saved}
          aria-label={saved ? "Remover dos salvos" : "Salvar"}
          disabled={pendingSave}
        >
          <Icon name={saved ? "bookmark-filled" : "bookmark"} size={17} />
          <span>Salvar</span>
          <span class="count tabular-nums">{savesCount}</span>
        </button>
      </form>

      <button type="button" class="action-btn share" onclick={() => void sharePost()}>
        <Icon name="share" size={17} />
        <span>Compartilhar link</span>
      </button>
    </footer>

    {#if shareStatus}
      <p class="share-status" role="status" aria-live="polite">{shareStatus}</p>
    {/if}

    {#if threadOpened}
      <CommentThread
        open={threadOpen}
        postId={post.id}
        {drafts}
        {now}
        onCountChange={(count) => (commentsCount = count)}
      />
    {/if}
  </div>
</article>

<form
  bind:this={deleteForm}
  method="POST"
  action={actionHref("excluir_publicacao")}
  use:enhance={deleteEnhance}
  class="hidden-form"
  aria-hidden="true"
  tabindex="-1"
>
  <input type="hidden" name="post_id" value={post.id} />
</form>

<ConfirmDialog
  bind:open={deleteOpen}
  title="Excluir publicação?"
  description="Esta publicação, suas curtidas, salvamentos e comentários serão removidos permanentemente."
  confirmLabel={deleting ? "Excluindo…" : "Excluir publicação"}
  cancelLabel="Cancelar"
  variant="destructive"
  busy={deleting}
  onConfirm={confirmDelete}
/>

<style>
  .post-card {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.95rem 1rem;
    border-bottom: 1px solid var(--divider-hairline);
    background: var(--surface-card);
    color: var(--text-body);
    transition: background-color 0.14s ease;
  }

  .post-card:hover {
    background: color-mix(in srgb, var(--surface-hover) 45%, var(--surface-card));
  }

  .avatar-col {
    flex: 0 0 auto;
    padding-top: 0.1rem;
  }

  .avatar-link {
    display: inline-flex;
    border-radius: 50%;
    text-decoration: none;
  }

  .avatar-link:focus-visible,
  .author-link:focus-visible,
  .board-chip:focus-visible,
  .icon-btn:focus-visible,
  .action-btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .post-main {
    min-width: 0;
    flex: 1 1 auto;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.4rem;
  }

  .post-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .author-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.3rem 0.45rem;
    min-width: 0;
  }

  .author-link {
    color: var(--text-strong);
    font: 700 var(--text-size-sm) / 1.3 var(--app-font-display);
    text-decoration: none;
  }

  .author-link:hover {
    text-decoration: underline;
    text-underline-offset: 2px;
  }

  .author-row :global(.role-chip) {
    padding: 0.08rem 0.45rem;
    font-size: 0.68rem;
    font-weight: 600;
  }

  .board-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    max-width: min(12rem, 100%);
    padding: 0.12rem 0.5rem;
    border: 1px solid color-mix(in srgb, var(--social-accent) 28%, transparent);
    border-radius: 999px;
    background: var(--social-accent-soft);
    color: var(--social-accent);
    font: 600 var(--text-size-xs) / 1.3 var(--app-font-body);
    text-decoration: none;
  }

  .board-chip :global(svg) {
    flex: 0 0 auto;
  }

  .board-chip span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .board-chip:hover {
    border-color: var(--social-accent);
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

  .icon-btn {
    display: inline-grid;
    place-items: center;
    flex: 0 0 auto;
    width: 1.9rem;
    height: 1.9rem;
    border: 1px solid transparent;
    border-radius: 50%;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      color 0.14s ease,
      background-color 0.14s ease;
  }

  .icon-btn:hover {
    color: var(--state-danger);
    background: var(--state-danger-soft);
  }

  .post-content {
    max-width: 80ch;
    margin: 0;
    color: var(--text-body);
    font-size: var(--text-size-body);
    line-height: var(--leading-body);
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .action-error {
    margin: 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
    line-height: 1.4;
  }

  .action-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.15rem 0.5rem;
    padding-top: 0.3rem;
    border-top: 1px solid var(--divider-hairline);
  }

  .action-form {
    display: inline-flex;
  }

  .action-btn {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    border: 0;
    border-radius: 999px;
    padding: 0.3rem 0.55rem;
    background: transparent;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) / 1.3 var(--app-font-body);
    cursor: pointer;
    transition:
      color 0.14s ease,
      background-color 0.14s ease,
      opacity 0.14s ease;
  }

  .action-btn:hover:not(:disabled) {
    color: var(--social-accent);
    background: var(--surface-hover);
  }

  .action-btn:disabled {
    opacity: 0.6;
    cursor: progress;
  }

  .action-btn.like.active {
    color: var(--state-danger);
  }

  .action-btn.like.active:hover {
    color: var(--state-danger);
    background: var(--state-danger-soft);
  }

  .action-btn.save.active {
    color: var(--social-accent);
    background: var(--social-accent-soft);
  }

  .action-btn.share:hover {
    color: var(--brand-strong);
  }

  .count {
    color: var(--text-subtle);
    font-family: var(--app-font-mono);
    font-size: 0.7rem;
  }

  .action-btn.active .count {
    color: inherit;
  }

  .share-status {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.4;
    overflow-wrap: anywhere;
  }

  .hidden-form {
    display: none;
  }

  @media (max-width: 640px) {
    .post-card {
      padding: 0.85rem 0.75rem;
    }

    .action-btn {
      padding: 0.28rem 0.45rem;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .post-card,
    .icon-btn,
    .action-btn {
      transition: none;
    }
  }
</style>
