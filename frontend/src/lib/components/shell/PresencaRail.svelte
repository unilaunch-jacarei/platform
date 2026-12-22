<script lang="ts">
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import PresencaSelector from "#lib/components/social/PresencaSelector/PresencaSelector.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";
  import {
    derivePresence,
    presencaLabel,
    type PresencaPreference
  } from "#lib/presenca.ts";
  import { useLocalPresenca } from "#lib/presenca-client.svelte.ts";

  type PresencaRailProps = {
    user: { nome: string; email: string; papelConta: PapelConta };
    activePonto: { boardTitle: string | null } | null;
    pathname: string;
  };

  let { user, activePonto, pathname }: PresencaRailProps = $props();

  // A preferência efetiva vive em localStorage (fonte de verdade no cliente).
  // Antes de montar, o rail usa a preferência do backend para não piscar no SSR.
  const getPreferencia = useLocalPresenca();
  let preferencia = $derived(getPreferencia());

  let displayName = $derived(user.nome || user.email);
  let presence = $derived(derivePresence({ preference: preferencia, activePonto, pathname }));
  // Estado de presença uma única vez: "Explorando o Início · Online".
  let stateLabel = $derived(presencaLabel(preferencia));
  let presenceLabel = $derived(
    presence.visible && presence.activity
      ? `${presence.activity} · ${stateLabel}`
      : stateLabel
  );
</script>

<section class="mini-card" aria-label="Seu perfil resumido">
  <div class="identity">
    <Avatar name={displayName} size="md" presence={presence.state} />
    <div class="who">
      <strong title={displayName}>{displayName}</strong>
      <span>{papelContaLabel(user.papelConta)}</span>
    </div>
  </div>
  <p class="presence-line" title={presenceLabel}>{presenceLabel}</p>
  <PresencaSelector {activePonto} {pathname} variant="compact" />
</section>

<style>
  .mini-card {
    display: grid;
    gap: 0.5rem;
    border: 1px solid var(--rail-border);
    border-radius: var(--app-radius-md);
    padding: 0.7rem 0.75rem;
    background: var(--surface-card);
  }

  .identity {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    min-width: 0;
  }

  .who {
    display: grid;
    min-width: 0;
    gap: 0.1rem;
  }

  .who strong {
    overflow: hidden;
    color: var(--text-strong);
    font: 700 0.84rem var(--app-font-display);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .who span {
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .presence-line {
    margin: 0;
    overflow: hidden;
    color: var(--text-muted);
    font: 600 0.72rem var(--app-font-display);
    line-height: 1.35;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
</style>
