<script lang="ts">
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import ProfileHoverCard from "#lib/components/social/ProfileHoverCard/ProfileHoverCard.svelte";
  import SeguirConexao from "#lib/components/social/SeguirConexao/SeguirConexao.svelte";
  import {
    buildAtivosAgora,
    buildAtivosAgoraFromPresenca,
    splitAtivosAgora,
    type AtivoAgora
  } from "#lib/ativos.ts";
  import type { ConexoesResumo } from "#lib/conexoes.ts";
  import type { PresencaAtivo } from "#lib/presenca.ts";

  type AtivosAgoraProps = {
    /** Conexões do usuário (`GET /api/v1/usuarios/me/conexoes`): seguindo, seguidores e colegas. */
    conexoes: ConexoesResumo;
    section: string;
    /** Presença ao vivo vinda de `GET /api/v1/presenca/ativos`. */
    presencas?: PresencaAtivo[];
  };

  let { conexoes, section, presencas }: AtivosAgoraProps = $props();

  let todos = $derived<AtivoAgora[]>(
    presencas ? buildAtivosAgoraFromPresenca(presencas) : buildAtivosAgora(conexoes)
  );
  let grupos = $derived(splitAtivosAgora(todos));
  let sugestoesVisiveis = $derived(grupos.sugestoes.slice(0, 5));
  let heading = $state<HTMLHeadingElement>();

  function focarTitulo() {
    heading?.focus();
  }
</script>

<aside class="ativos" aria-label="Ativos agora">
  <header class="panel-header">
    <div class="title-row">
      <Icon name="users" size={16} class="title-icon" />
      <h2 bind:this={heading} tabindex="-1">Ativos agora</h2>
      {#if grupos.online.length > 0}
        <span class="live-count tabular-nums" aria-label={`${grupos.online.length} ativos`}>
          {grupos.online.length}
        </span>
      {/if}
    </div>
    <p class="subtitle">
      {section === "oportunidades"
        ? "Colegas e Conexões na plataforma"
        : "O que sua rede está construindo agora"}
    </p>
  </header>

  {#if grupos.online.length > 0}
    <section class="group" aria-label="Ativos no momento">
      <ul class="cards">
        {#each grupos.online as ativo (ativo.id)}
          <li class="active-card" class:focused={ativo.state === "focused"}>
            <ProfileHoverCard usuarioId={ativo.id} nome={ativo.label}>
              <a class="person-link" href={`/pessoas/${ativo.id}`}>
                <Avatar
                  name={ativo.label}
                  size="sm"
                  presence={ativo.state}
                  decorative
                />
                <div class="person-body">
                  <span class="person-name">{ativo.label}</span>
                  {#if ativo.activity}
                    <span class="person-activity">{ativo.activity}</span>
                  {:else}
                    <span class="person-activity">
                      {ativo.state === "focused" ? "Focado agora" : "Online agora"}
                    </span>
                  {/if}
                </div>
              </a>
            </ProfileHoverCard>
            {#if ativo.projetoTitulo}
              <div class="card-meta">
                <Chip tone="social" class="project-chip" title={ativo.projetoTitulo}>
                  <Icon name="folder" size={12} />
                  <span class="project-chip-text">{ativo.projetoTitulo}</span>
                </Chip>
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
  {:else if todos.length > 0}
    <div class="quiet-card">
      <Icon name="moon" size={16} class="quiet-icon" />
      <p>Silêncio por aqui agora. Quando alguém abrir um Projeto ou Ponto, aparece aqui.</p>
    </div>
  {:else}
    <div class="quiet-card">
      <Icon name="compass" size={16} class="quiet-icon" />
      <p>Siga colegas de Projeto para acompanhar o que estão construindo aqui.</p>
    </div>
  {/if}

  {#if sugestoesVisiveis.length > 0}
    <section class="group" aria-label="Colegas para seguir">
      <h3 class="section-heading">
        <span>Colegas para seguir</span>
        <span class="count tabular-nums">{grupos.sugestoes.length}</span>
      </h3>
      <ul class="compact-list">
        {#each sugestoesVisiveis as pessoa (pessoa.id)}
          <li class="suggestion-row">
            <ProfileHoverCard usuarioId={pessoa.id} nome={pessoa.label} onFocusLost={focarTitulo}>
              <a class="compact-link" href={`/pessoas/${pessoa.id}`}>
                <Avatar
                  name={pessoa.label}
                  size="xs"
                  presence={pessoa.state}
                  decorative
                />
                <span class="compact-name">{pessoa.label}</span>
              </a>
            </ProfileHoverCard>
            <SeguirConexao
              usuarioId={pessoa.id}
              seguindo={false}
              nome={pessoa.label}
              size="sm"
              onFocusLost={focarTitulo}
            />
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  {#if grupos.offline.length > 0}
    <section class="group" aria-label="Offline">
      <h3 class="section-heading">
        <span>Offline</span>
        <span class="count tabular-nums">{grupos.offline.length}</span>
      </h3>
      <ul class="compact-list">
        {#each grupos.offline as pessoa (pessoa.id)}
          <li>
            <ProfileHoverCard usuarioId={pessoa.id} nome={pessoa.label}>
              <a class="compact-link offline-link" href={`/pessoas/${pessoa.id}`}>
                <Avatar
                  name={pessoa.label}
                  size="xs"
                  presence="offline"
                  decorative
                />
                <span class="compact-name">{pessoa.label}</span>
              </a>
            </ProfileHoverCard>
          </li>
        {/each}
      </ul>
    </section>
  {/if}
</aside>

<style>
  .ativos {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    gap: 1.15rem;
    min-width: 0;
  }

  .panel-header {
    display: grid;
    gap: 0.25rem;
  }

  .title-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
  }

  .title-row :global(.title-icon) {
    color: var(--social-accent);
    flex: 0 0 auto;
  }

  h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 0.96rem var(--app-font-display);
    letter-spacing: -0.015em;
  }

  .live-count {
    margin-left: auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 1.35rem;
    height: 1.35rem;
    padding: 0 0.4rem;
    border-radius: 999px;
    background: var(--state-success-soft);
    color: var(--state-success);
    font: 700 var(--text-size-xs) var(--app-font-body);
  }

  .subtitle {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.4;
  }

  .group {
    display: grid;
    gap: 0.55rem;
  }

  .section-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin: 0;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
  }

  .count {
    color: var(--text-subtle);
  }

  .cards {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.6rem;
    margin: 0;
    padding: 0;
    min-width: 0;
    list-style: none;
  }

  .active-card {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.55rem;
    min-width: 0;
    padding: 0.72rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-card);
    overflow: hidden;
    transition:
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .active-card:hover {
    border-color: var(--border-strong);
    background: var(--surface-hover);
  }

  .active-card.focused {
    border-color: color-mix(in srgb, var(--presence-focused) 42%, var(--border-subtle));
  }

  .person-link {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
    min-width: 0;
    text-decoration: none;
    color: inherit;
    border-radius: var(--app-radius-sm);
  }

  .person-link:focus-visible,
  .compact-link:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  .person-body {
    display: grid;
    gap: 0.15rem;
    min-width: 0;
    flex: 1 1 auto;
  }

  .person-name {
    color: var(--text-strong);
    font: 600 var(--text-size-sm) var(--app-font-body);
    line-height: 1.3;
    overflow-wrap: anywhere;
  }

  .person-activity {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .card-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    min-width: 0;
    padding-left: 2.5rem;
  }

  .card-meta :global(.project-chip) {
    max-width: 100%;
    min-width: 0;
    overflow: hidden;
  }

  .card-meta :global(.project-chip-text) {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .quiet-card {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
    padding: 0.8rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
  }

  .quiet-card :global(.quiet-icon) {
    color: var(--text-subtle);
    flex: 0 0 auto;
    margin-top: 0.1rem;
  }

  .quiet-card p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.45;
  }

  .compact-list {
    display: grid;
    gap: 0.35rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .suggestion-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    min-width: 0;
  }

  .compact-link {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    min-width: 0;
    flex: 1 1 auto;
    padding: 0.28rem 0.35rem;
    border-radius: var(--app-radius-sm);
    text-decoration: none;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    line-height: 1.3;
    transition: background-color 120ms ease;
  }

  .compact-link:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .offline-link {
    color: var(--text-muted);
  }

  .compact-name {
    min-width: 0;
    flex: 1 1 auto;
    overflow-wrap: anywhere;
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  @media (prefers-reduced-motion: reduce) {
    .active-card,
    .compact-link {
      transition: none;
    }
  }
</style>
