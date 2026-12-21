<script lang="ts">
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import PresencaSelector from "#lib/components/social/PresencaSelector/PresencaSelector.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";
  import {
    derivePresence,
    presencaStatusLabel,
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
  let preferencia = useLocalPresenca();

  let displayName = $derived(user.nome || user.email);
  let presence = $derived(derivePresence({ preference: preferencia, activePonto, pathname }));
  let presenceLabel = $derived(presencaStatusLabel(presence));
</script>

<section class="mini-card" aria-label="Seu perfil resumido">
  <div class="identity">
    <Avatar name={displayName} size="md" presence={presence.state} />
    <div class="who">
      <strong title={displayName}>{displayName}</strong>
      <span>{papelContaLabel(user.papelConta)}</span>
    </div>
  </div>
  <PresenceDot state={presence.state} label={presenceLabel} />
  <PresencaSelector {activePonto} {pathname} variant="compact" />
</section>

<style>
  .mini-card {
    display: grid;
    gap: 0.55rem;
    border: 1px solid var(--rail-border);
    border-radius: var(--app-radius-md);
    padding: 0.65rem;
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
    font: 700 0.82rem var(--app-font-display);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .who span {
    color: var(--text-muted);
    font-size: 0.7rem;
  }
</style>
