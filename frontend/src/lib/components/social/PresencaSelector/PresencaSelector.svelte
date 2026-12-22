<script lang="ts">
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import {
    derivePresence,
    PRESENCA_OPTIONS,
    presencaStatusLabel,
    type DerivedPresence,
    type PresenceState,
    type PresencaPreference
  } from "#lib/presenca.ts";
  import { choosePresenca, useLocalPresenca } from "#lib/presenca-client.svelte.ts";

  type PresencaSelectorProps = {
    activePonto: { boardTitle: string | null } | null;
    pathname: string;
    /** Compacta (rail) ou completa (Currículo Vivo). */
    variant?: "compact" | "full";
  };

  let {
    activePonto,
    pathname,
    variant = "compact"
  }: PresencaSelectorProps = $props();

  // A preferência vive em localStorage (fonte de verdade no cliente). O estado
  // começa lendo o storage (no SSR cai em "online") e troca de valor com o
  // clique; o backend guarda o mesmo estado via PATCH /api/presenca.
  const getPreferencia = useLocalPresenca();
  let preferencia = $derived(getPreferencia());

  async function persist(next: PresencaPreference) {
    try {
      await fetch("/api/presenca", {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ estado: next })
      });
    } catch {
      // Falha de rede: a preferência continua valendo localmente (localStorage).
    }
  }

  function choose(next: PresencaPreference) {
    void persist(choosePresenca(next));
  }

  let presencaDerivada: DerivedPresence = $derived(
    derivePresence({ preference: preferencia, activePonto, pathname })
  );
  let presencaState: PresenceState = $derived(presencaDerivada.state);
  let statusLabel: string = $derived(presencaStatusLabel(presencaDerivada));
</script>

<div class="presenca {variant}" data-preference={preferencia}>
  {#if variant === "full"}
    <PresenceDot state={presencaState} label={statusLabel} />
    {#if presencaDerivada.visible && presencaDerivada.description}
      <p class="activity">{presencaDerivada.description}</p>
    {/if}
  {/if}

  <div class="options" role="radiogroup" aria-label="Estado da sua Presença">
    {#each PRESENCA_OPTIONS as option (option.value)}
      <button
        type="button"
        role="radio"
        class="option"
        class:selected={preferencia === option.value}
        aria-checked={preferencia === option.value}
        title={option.hint}
        onclick={() => choose(option.value)}
      >
        {option.label}
      </button>
    {/each}
  </div>

  {#if variant === "full"}
    <p class="hint">
      Sua Presença é derivada de dados reais: Ponto ativo vence a rota atual, e o Companion
      aparece na descrição quando há Ponto ativo. Em Invisível, a atividade fica escondida.
    </p>
  {/if}
</div>

<style>
  .presenca {
    display: grid;
    gap: 0.4rem;
  }

  .compact .options {
    gap: 0.25rem;
  }

  /* Compacto (rail): 3 opções em uma linha, alvo confortável de toque. */
  .compact .option {
    flex: 1 1 0;
    min-width: 0;
    min-height: 2rem;
    padding: 0.3rem 0.25rem;
    font-size: 0.68rem;
  }

  .activity,
  .hint {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.72rem;
    line-height: 1.45;
  }

  .options {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  .option {
    border: 1px solid var(--border-default);
    border-radius: 999px;
    padding: 0.3rem 0.55rem;
    background: transparent;
    color: var(--text-muted);
    font: 700 0.7rem var(--app-font-display);
    cursor: pointer;
    transition: background 0.15s, color 0.15s, border-color 0.15s;
  }

  .option:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .option:hover {
    background: var(--surface-hover);
    color: var(--text-body);
  }

  .option.selected {
    border-color: var(--brand-strong);
    background: var(--brand-soft);
    color: var(--text-strong);
  }

  .full {
    gap: 0.6rem;
  }

  .full .option {
    min-height: 2.25rem;
    padding: 0.45rem 0.8rem;
    font-size: 0.78rem;
  }
</style>
