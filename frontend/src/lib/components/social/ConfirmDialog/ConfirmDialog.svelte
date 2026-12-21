<script lang="ts">
  import type { Snippet } from "svelte";

  type ConfirmVariant = "neutral" | "destructive";

  type ConfirmDialogProps = {
    open?: boolean;
    title: string;
    description?: string;
    confirmLabel?: string;
    cancelLabel?: string;
    variant?: ConfirmVariant;
    busy?: boolean;
    onConfirm?: () => void | Promise<void>;
    onCancel?: () => void;
    children?: Snippet;
  };

  let {
    open = $bindable(false),
    title,
    description = "",
    confirmLabel = "Confirmar",
    cancelLabel = "Cancelar",
    variant = "neutral",
    busy = false,
    onConfirm,
    onCancel,
    children
  }: ConfirmDialogProps = $props();

  let dialogEl = $state<HTMLDialogElement | null>(null);
  let cancelBtn = $state<HTMLButtonElement | null>(null);
  let confirmBtn = $state<HTMLButtonElement | null>(null);
  let previouslyFocused: HTMLElement | null = null;

  const uid = $props.id();
  const titleId = `${uid}-title`;
  const descId = `${uid}-desc`;

  $effect(() => {
    const dialog = dialogEl;
    if (!dialog) return;

    if (open) {
      if (!dialog.open) {
        previouslyFocused =
          document.activeElement instanceof HTMLElement ? document.activeElement : null;
        dialog.showModal();
        const target = variant === "destructive" ? cancelBtn : confirmBtn;
        target?.focus();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  });

  function closeWithCancel() {
    if (busy) return;
    open = false;
    onCancel?.();
  }

  function handleCancel(event: Event) {
    event.preventDefault();
    closeWithCancel();
  }

  function handleClose() {
    if (open) open = false;
    const prev = previouslyFocused;
    previouslyFocused = null;
    if (prev && prev.isConnected) {
      prev.focus();
    }
  }

  function handleBackdropClick(event: MouseEvent) {
    if (event.target === dialogEl) {
      closeWithCancel();
    }
  }

  async function handleConfirm() {
    if (busy) return;
    await onConfirm?.();
  }
</script>

<dialog
  bind:this={dialogEl}
  class="confirm-dialog {variant}"
  aria-labelledby={titleId}
  aria-describedby={description || children ? descId : undefined}
  oncancel={handleCancel}
  onclose={handleClose}
  onclick={handleBackdropClick}
>
  <div class="surface">
    <header class="header">
      <h2 id={titleId} class="title">{title}</h2>
    </header>

    {#if description || children}
      <div id={descId} class="body">
        {#if description}
          <p class="description">{description}</p>
        {/if}
        {@render children?.()}
      </div>
    {/if}

    <footer class="actions">
      <button
        bind:this={cancelBtn}
        type="button"
        class="btn cancel"
        disabled={busy}
        onclick={closeWithCancel}
      >
        {cancelLabel}
      </button>
      <button
        bind:this={confirmBtn}
        type="button"
        class="btn confirm {variant}"
        disabled={busy}
        aria-busy={busy}
        onclick={handleConfirm}
      >
        {busy ? "Processando…" : confirmLabel}
      </button>
    </footer>
  </div>
</dialog>

<style>
  .confirm-dialog {
    width: min(26rem, calc(100vw - 2rem));
    padding: 0;
    margin: auto;
    border: 1px solid var(--modal-border);
    border-radius: var(--app-radius-lg);
    background: var(--modal-bg);
    color: var(--text-body);
    box-shadow: var(--modal-shadow);
    overscroll-behavior: contain;
  }

  .confirm-dialog::backdrop {
    background: var(--scrim-bg);
    backdrop-filter: blur(2px);
  }

  .surface {
    display: flex;
    flex-direction: column;
    gap: 1rem;
    padding: 1.25rem;
  }

  .header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .title {
    margin: 0;
    font: 700 var(--text-size-lg) var(--app-font-display);
    color: var(--text-strong);
    text-wrap: balance;
  }

  .body {
    display: flex;
    flex-direction: column;
    gap: 0.6rem;
    font-size: var(--text-size-sm);
    line-height: 1.5;
    color: var(--text-muted);
  }

  .description {
    margin: 0;
  }

  .actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 0.6rem;
    padding-top: 0.25rem;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 2.35rem;
    padding: 0.45rem 1rem;
    border-radius: var(--app-radius-sm);
    font: 600 var(--text-size-sm) var(--app-font-body);
    cursor: pointer;
    border: 1px solid transparent;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .btn:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .btn:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  @media (forced-colors: active) {
    .btn:focus-visible {
      outline: 2px solid CanvasText;
    }
  }

  .btn.cancel {
    background: var(--surface-soft);
    color: var(--text-body);
    border-color: var(--border-default);
  }

  .btn.cancel:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .btn.confirm.neutral {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.confirm.neutral:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .btn.confirm.destructive {
    background: var(--destructive);
    color: var(--destructive-foreground);
  }

  .btn.confirm.destructive:hover:not(:disabled) {
    filter: brightness(1.08);
  }
</style>
