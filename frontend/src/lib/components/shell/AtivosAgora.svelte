<script lang="ts">
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";

  type AtivosAgoraProps = {
    /** Colegas de Projeto (nomes) — listados sem Presença visível por enquanto. */
    colleagues: string[];
    section: string;
  };

  let { colleagues, section }: AtivosAgoraProps = $props();
  let uniqueColleagues = $derived([...new Set(colleagues.filter(Boolean))]);
</script>

<aside class="ativos" aria-label="Ativos agora">
  <header class="panel-header">
    <span class="kicker">{section === "inicio" ? "Comunidade" : "Agora"}</span>
    <h2>Ativos agora</h2>
  </header>

  <div class="neutral">
    <PresenceDot state="offline" label="Presença de terceiros em breve" />
    <p>
      A Presença ao vivo das suas Conexões ainda não está disponível. Até lá, os
      estados ficam neutros — nada de "online" inventado.
    </p>
  </div>

  {#if uniqueColleagues.length > 0}
    <section class="group" aria-label="Colegas de Projeto">
      <h3>Colegas de Projeto</h3>
      <ul>
        {#each uniqueColleagues as colleague (colleague)}
          <li>
            <Avatar name={colleague} size="sm" />
            <span>{colleague}</span>
          </li>
        {/each}
      </ul>
    </section>
  {:else}
    <p class="empty">Você ainda não tem colegas de Projeto visíveis.</p>
  {/if}
</aside>

<style>
  .ativos {
    display: grid;
    align-content: start;
    gap: 1rem;
  }

  .kicker {
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  h2 {
    margin: 0.2rem 0 0;
    color: var(--text-strong);
    font: 800 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .neutral {
    display: grid;
    gap: 0.5rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.75rem;
    background: var(--surface-soft);
  }

  .neutral p {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.74rem;
    line-height: 1.5;
  }

  .group {
    display: grid;
    gap: 0.5rem;
  }

  h3 {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  ul {
    display: grid;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    color: var(--text-body);
    font-size: 0.78rem;
  }

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.72rem;
  }
</style>
