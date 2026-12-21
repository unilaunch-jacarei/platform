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
    aria-pressed={seguindo}
    aria-label={`${conexaoBotaoLabel(seguindo)} ${nome}`}
    title={conexaoBotaoLabel(seguindo)}
  >
    {conexaoBotaoLabel(seguindo)}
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
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-body);
    font: 700 0.66rem var(--app-font-display);
    padding: 0.22rem 0.5rem;
    white-space: nowrap;
    cursor: pointer;
  }

  .seguir-btn:hover {
    background: var(--surface-hover);
  }

  .seguir-btn.active {
    border-color: var(--brand);
    background: var(--brand);
    color: var(--brand-fg);
  }

  .seguir-btn.active:hover {
    background: var(--brand-strong);
  }

  .seguir-btn:disabled {
    opacity: 0.6;
    cursor: progress;
  }

  .seguir-btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .seguir-form.sm .seguir-btn {
    padding: 0.18rem 0.42rem;
    font-size: 0.62rem;
  }
</style>
