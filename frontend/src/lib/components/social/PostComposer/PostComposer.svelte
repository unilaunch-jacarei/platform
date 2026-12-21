<script lang="ts">
  import { enhance, type SubmitFunction } from "$app/forms";
  import Icon from "../../atoms/Icon/Icon.svelte";
  import Avatar from "../Avatar/Avatar.svelte";
  import type { ProjetoOption } from "#lib/projeto.ts";
  import {
    MAX_SOCIAL_CONTENT,
    socialCharCount,
    validatePostContent
  } from "#lib/social.ts";

  type PostComposerProps = {
    userName: string;
    projetos?: ProjetoOption[];
  };

  let { userName, projetos = [] }: PostComposerProps = $props();

  const uid = $props.id();
  const textareaId = `${uid}-content`;
  const counterId = `${uid}-counter`;

  let content = $state("");
  let boardId = $state("");
  let submitting = $state(false);
  let error = $state<string | null>(null);

  let count = $derived(socialCharCount(content));
  let overLimit = $derived(count > MAX_SOCIAL_CONTENT);
  let nearLimit = $derived(!overLimit && count >= MAX_SOCIAL_CONTENT - 50);
  let canSubmit = $derived(
    content.trim().length > 0 && !overLimit && !submitting
  );

  const composerEnhance: SubmitFunction = ({ cancel }) => {
    const validation = validatePostContent(content);
    if (!validation.ok) {
      error = validation.error;
      cancel();
      return;
    }
    error = null;
    submitting = true;
    return async ({ result, update }) => {
      if (result.type === "success") {
        content = "";
        boardId = "";
        submitting = false;
        await update({ reset: false });
        return;
      }
      submitting = false;
      if (result.type === "failure") {
        const message = result.data?.error;
        error =
          typeof message === "string"
            ? message
            : "Não foi possível publicar agora. Tente novamente.";
      } else if (result.type === "redirect") {
        await update();
      } else {
        error = "Não foi possível publicar agora. Tente novamente.";
      }
    };
  };
</script>

<form
  class="composer"
  method="POST"
  action="?/publicar"
  use:enhance={composerEnhance}
>
  <div class="avatar-col">
    <Avatar name={userName} size="md" decorative />
  </div>

  <div class="composer-main">
    <label class="sr-only" for={textareaId}>
      O que você está construindo?
    </label>
    <textarea
      id={textareaId}
      name="content"
      bind:value={content}
      rows="3"
      maxlength={MAX_SOCIAL_CONTENT}
      placeholder="Compartilhe uma novidade ou ideia com a comunidade…"
      aria-describedby={counterId}
    ></textarea>

    <div class="composer-footer">
      <div class="composer-meta">
        <label class="project-select">
          <span class="sr-only">Vincular a um Projeto (opcional)</span>
          <Icon name="folder" size={14} />
          <select
            name="board_id"
            bind:value={boardId}
            aria-label="Vincular a um Projeto (opcional)"
          >
            <option value="">Sem Projeto · visível a todos</option>
            {#each projetos as projeto (projeto.id)}
              <option value={projeto.id}>{projeto.title}</option>
            {/each}
          </select>
        </label>

        <span
          id={counterId}
          class="counter tabular-nums"
          class:near={nearLimit}
          class:over={overLimit}
          aria-live="polite"
        >
          {count}/{MAX_SOCIAL_CONTENT}
        </span>
      </div>

      <button
        type="submit"
        class="publish-btn"
        disabled={!canSubmit}
        aria-busy={submitting}
      >
        <Icon name="send" size={15} />
        <span>{submitting ? "Publicando…" : "Publicar"}</span>
      </button>
    </div>

    {#if error}
      <p class="composer-error" role="alert">{error}</p>
    {/if}
  </div>
</form>

<style>
  .composer {
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
    padding: 0.95rem 1rem;
    border-bottom: 1px solid var(--divider-hairline);
    background: var(--surface-card);
  }

  .avatar-col {
    flex: 0 0 auto;
    padding-top: 0.1rem;
  }

  .composer-main {
    flex: 1 1 auto;
    min-width: 0;
    display: grid;
    gap: 0.6rem;
  }

  textarea {
    width: 100%;
    min-height: 4.5rem;
    resize: vertical;
    padding: 0.65rem 0.75rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-input);
    color: var(--text-strong);
    font: 400 var(--text-size-body) / var(--leading-body) var(--app-font-body);
    line-height: 1.5;
    transition:
      border-color 0.14s ease,
      box-shadow 0.14s ease;
  }

  textarea::placeholder {
    color: var(--text-subtle);
  }

  textarea:focus-visible {
    outline: none;
    border-color: var(--brand);
    box-shadow: var(--focus-ring);
  }

  .composer-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.55rem 0.75rem;
  }

  .composer-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem 0.75rem;
    min-width: 0;
  }

  .project-select {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    max-width: 100%;
    padding: 0.22rem 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: 999px;
    background: var(--surface-soft);
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
  }

  .project-select:focus-within {
    border-color: var(--brand);
    box-shadow: var(--focus-ring);
  }

  .project-select select {
    min-width: 0;
    max-width: 14rem;
    border: 0;
    background: transparent;
    color: var(--text-body);
    font: inherit;
    cursor: pointer;
  }

  .project-select select:focus-visible {
    outline: none;
  }

  .counter {
    color: var(--text-subtle);
    font: 600 var(--text-size-xs) / 1 var(--app-font-mono);
  }

  .counter.near {
    color: var(--state-warning);
  }

  .counter.over {
    color: var(--state-danger);
  }

  .publish-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.4rem;
    min-height: 2.15rem;
    padding: 0.45rem 1rem;
    border: 1px solid var(--brand);
    border-radius: 999px;
    background: var(--brand);
    color: var(--brand-fg);
    font: 700 var(--text-size-sm) / 1 var(--app-font-display);
    cursor: pointer;
    transition:
      background-color 0.14s ease,
      border-color 0.14s ease,
      opacity 0.14s ease;
  }

  .publish-btn:hover:not(:disabled) {
    background: var(--brand-strong);
    border-color: var(--brand-strong);
  }

  .publish-btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .publish-btn:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }

  .composer-error {
    margin: 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
    line-height: 1.4;
  }

  @media (max-width: 640px) {
    .composer {
      padding: 0.85rem 0.75rem;
    }

    .composer-footer {
      align-items: flex-start;
      flex-direction: column;
    }

    .publish-btn {
      width: 100%;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    textarea,
    .publish-btn {
      transition: none;
    }
  }
</style>
