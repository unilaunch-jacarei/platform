<script lang="ts">
  import { enhance } from "$app/forms";
  import { conexaoBotaoLabel } from "#lib/conexoes.ts";

  /**
   * Botão de seguir/deixar de seguir (Conexão assimétrica, ADR 0002 item 5):
   * o clique é imediato — não há pedido de aprovação nem botão de "aceitar".
   * Substitui o alvo pelo vínculo atual (`?/seguir`/`?/deixar_de_seguir` em
   * `+page.server.ts`) e revalida o load da página ao concluir.
   */
  type SeguirConexaoProps = {
    usuarioId: string;
    /** Usuário que o usuário atual já segue (estado do vínculo). */
    seguindo: boolean;
    /** Nome exibido do participante, para o rótulo acessível ("Seguir Ana"). */
    nome: string;
    size?: "sm" | "md";
  };

  let { usuarioId, seguindo, nome, size = "sm" }: SeguirConexaoProps = $props();
  let enviando = $state(false);
  let label = $derived(enviando ? "Atualizando…" : conexaoBotaoLabel(seguindo));
</script>

<form
  method="POST"
  action={seguindo ? "?/deixar_de_seguir" : "?/seguir"}
  class="seguir-form {size}"
  use:enhance={() => {
    enviando = true;
    return async ({ update }) => {
      try {
        await update();
      } finally {
        enviando = false;
      }
    };
  }}
>
  <input type="hidden" name="usuario_id" value={usuarioId} />
  <button
    type="submit"
    class="seguir-btn"
    class:active={seguindo}
    disabled={enviando}
    aria-busy={enviando}
    aria-pressed={seguindo}
    aria-label={`${conexaoBotaoLabel(seguindo)} ${nome}`}
    title={conexaoBotaoLabel(seguindo)}
  >
    {#if enviando}
      <span class="spinner" aria-hidden="true"></span>
    {/if}
    <span>{label}</span>
  </button>
</form>

<style>
  .seguir-form {
    margin: 0;
    flex: 0 0 auto;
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

  .seguir-btn:hover:not(:disabled) {
    background: var(--surface-hover);
    border-color: var(--social-accent);
    color: var(--text-strong);
  }

  .seguir-btn.active {
    border-color: var(--brand);
    background: var(--brand);
    color: var(--brand-fg);
  }

  .seguir-btn.active:hover:not(:disabled) {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
    color: var(--brand-fg);
  }

  .seguir-btn:disabled {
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

  .seguir-form.sm .seguir-btn {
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
