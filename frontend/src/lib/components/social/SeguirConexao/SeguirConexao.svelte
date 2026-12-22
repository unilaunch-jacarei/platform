<script lang="ts">
  import { page } from "$app/state";
  import { atualizarConexao } from "#lib/connection-client.ts";
  import { conexaoBotaoLabel } from "#lib/conexoes.ts";

  type SeguirConexaoProps = {
    usuarioId: string;
    /** Usuário que o usuário atual já segue (estado do vínculo). */
    seguindo: boolean;
    /** Nome exibido do participante, para o rótulo acessível ("Seguir Ana"). */
    nome: string;
    size?: "sm" | "md";
    onFocusLost?: () => void;
  };

  const erroId = $props.id();
  let { usuarioId, seguindo, nome, size = "sm", onFocusLost }: SeguirConexaoProps = $props();
  let enviando = $state(false);
  let erro = $state("");
  let label = $derived(enviando ? "Atualizando…" : conexaoBotaoLabel(seguindo));

  async function toggleFollow(event: MouseEvent & { currentTarget: HTMLButtonElement }) {
    if (enviando) return;
    enviando = true;
    erro = "";
    const mensagem = seguindo
      ? "Não foi possível deixar de seguir. Tente novamente."
      : "Não foi possível seguir. Tente novamente.";
    const trigger = event.currentTarget;
    const hadFocus = document.activeElement === trigger;
    try {
      await atualizarConexao(page.data.userId ?? null, usuarioId, !seguindo);
      if (hadFocus && !trigger.isConnected && document.activeElement === document.body) {
        onFocusLost?.();
      }
    } catch {
      erro = mensagem;
    } finally {
      enviando = false;
    }
  }
</script>

<div class="seguir-acao {size}">
  <button
    type="button"
    class="seguir-btn"
    class:active={seguindo}
    onclick={toggleFollow}
    aria-disabled={enviando}
    aria-busy={enviando}
    aria-pressed={seguindo}
    aria-describedby={erro ? erroId : undefined}
    aria-label={`${conexaoBotaoLabel(seguindo)} ${nome}`}
    title={conexaoBotaoLabel(seguindo)}
  >
    {#if enviando}
      <span class="spinner" aria-hidden="true"></span>
    {/if}
    <span>{label}</span>
  </button>
  <p class="erro" id={erroId} role="alert">{erro}</p>
</div>

<style>
  .seguir-acao {
    flex: 0 0 auto;
  }

  .erro {
    max-inline-size: 8rem;
    margin: 0.25rem 0 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
    line-height: 1.35;
  }

  .erro:empty {
    margin: 0;
  }

  .seguir-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-height: 2.25rem;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    background: transparent;
    color: var(--text-body);
    font: 600 var(--text-size-xs) var(--app-font-body);
    padding: 0.35rem 0.9rem;
    white-space: nowrap;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .seguir-btn:hover:not([aria-disabled="true"]) {
    background: var(--surface-hover);
    border-color: var(--social-accent);
    color: var(--text-strong);
  }

  .seguir-btn.active {
    border-color: var(--brand);
    background: var(--brand);
    color: var(--brand-fg);
  }

  .seguir-btn.active:hover:not([aria-disabled="true"]) {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
    color: var(--brand-fg);
  }

  .seguir-btn[aria-disabled="true"] {
    opacity: 0.7;
    cursor: progress;
  }

  .seguir-btn:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  @media (forced-colors: active) {
    .seguir-btn:focus-visible {
      outline: 2px solid CanvasText;
    }
  }

  .seguir-acao.sm .seguir-btn {
    min-height: 2rem;
    padding: 0.25rem 0.72rem;
  }

  .spinner {
    width: 0.75rem;
    height: 0.75rem;
    border-radius: 50%;
    border: 2px solid currentColor;
    border-top-color: transparent;
    animation: ul-spin 0.65s linear infinite;
  }

  @keyframes ul-spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .spinner {
      animation: none;
      opacity: 0.6;
    }
  }
</style>
