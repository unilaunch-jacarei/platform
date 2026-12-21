<script lang="ts">
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import {
    ATIVOS_NEUTROS_NOTA,
    buildAtivosAgora,
    type AtivoAgora
  } from "#lib/ativos.ts";
  import type { ConexoesResumo } from "#lib/conexoes.ts";

  type AtivosAgoraProps = {
    /** Conexões do usuário (`GET /api/v1/usuarios/me/conexoes`): seguindo, seguidores e colegas. */
    conexoes: ConexoesResumo;
    section: string;
  };

  let { conexoes, section }: AtivosAgoraProps = $props();
  // Sem presença de terceiros: todos os contatos recebem estado neutro.
  let ativos = $derived<AtivoAgora[]>(buildAtivosAgora(conexoes));
</script>

<aside class="ativos" aria-label="Ativos agora">
  <header class="panel-header">
    <span class="kicker">{section === "inicio" ? "Comunidade" : "Agora"}</span>
    <h2>Ativos agora</h2>
  </header>

  <div class="neutral">
    <PresenceDot state="offline" label="Presença de terceiros em breve" />
    <p>{ATIVOS_NEUTROS_NOTA}</p>
  </div>

  {#if ativos.length > 0}
    <section class="group" aria-label="Conexões">
      <h3>Conexões</h3>
      <ul>
        {#each ativos as ativo (ativo.id)}
          <li class="contato">
            <Avatar name={ativo.label} size="sm" presence={ativo.state} />
            <span class="contato-name">{ativo.label}</span>
            <PresenceDot state={ativo.state} label={ativo.statusLabel} />
          </li>
        {/each}
      </ul>
    </section>
  {:else}
    <p class="empty">
      Você ainda não tem Conexões. Siga colegas de Projeto para acompanhá-los aqui.
    </p>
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

  .contato-name {
    min-width: 0;
    flex: 1 1 auto;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.72rem;
  }
</style>
