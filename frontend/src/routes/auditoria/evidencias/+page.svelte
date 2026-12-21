<script lang="ts">
  import { page } from '$app/state';
  import type { PageData } from './$types';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import {
    formatCapturedAt,
    formatDuration,
    screenshotContentUrl
  } from '#lib/screenshots.ts';

  let { data }: { data: PageData } = $props();
  let evidencias = $derived(data.evidencias ?? null);
  let boards = $derived(data.boards ?? []);
  let selectedBoardId = $derived(data.selectedBoardId ?? null);

  function boardHref(boardId: string): string {
    return `/auditoria/evidencias?board=${encodeURIComponent(boardId)}`;
  }
</script>

<svelte:head>
  <title>Auditoria de Evidências | UniLaunch</title>
  <meta
    name="description"
    content="Consulta excepcional das Evidências pelo Moderador na UniLaunch."
  />
</svelte:head>

<main class="auditoria-page reading-column" aria-labelledby="auditoria-titulo">
  <header class="page-header">
    <p class="eyebrow">Moderador</p>
    <h1 id="auditoria-titulo">Auditoria de Evidências</h1>
    <p class="subtitle">
      As Evidências capturadas pelo Companion são referência de Auditoria e não aparecem na
      interface comum de Projetos. Esta consulta fica restrita ao Moderador.
    </p>
  </header>

  {#if boards.length > 1}
    <nav class="board-picker" aria-label="Projetos">
      {#each boards as board (board.id)}
        <a
          class="board-option"
          class:active={board.id === selectedBoardId}
          aria-current={board.id === selectedBoardId ? 'page' : undefined}
          href={boardHref(board.id)}
        >
          {board.title}
        </a>
      {/each}
    </nav>
  {/if}

  {#if data.unavailable}
    <section class="empty-state" role="status">
      <h2>Não foi possível carregar as Evidências</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if boards.length === 0}
    <section class="empty-state">
      <h2>Nenhum Projeto para auditar</h2>
      <p>Assim que houver Projetos com Evidências registradas pelo Companion, elas aparecem aqui.</p>
    </section>
  {:else if !evidencias || evidencias.tasks.length === 0}
    <section class="empty-state">
      <h2>Nenhuma Evidência registrada</h2>
      <p>
        O Companion ainda não registrou capturas neste Projeto. As capturas só existem a partir
        de uma sessão ativa de um Desenvolvedor em uma Tarefa.
      </p>
    </section>
  {:else}
    <p class="summary">
      <Chip tone="brand">{evidencias.totalScreenshots} capturas</Chip>
      <span class="summary-board">{evidencias.boardTitle}</span>
    </p>

    <ul class="task-groups">
      {#each evidencias.tasks as group (group.taskId ?? `removed-${group.taskTitle}`)}
        <li class="task-group">
          <header class="group-header">
            <div class="group-title">
              <h2>{group.taskTitle}</h2>
              {#if group.columnName}
                <span class="group-column">{group.columnName}</span>
              {/if}
            </div>
            <div class="group-meta">
              {#if group.assignee}
                <span class="group-assignee">
                  {group.assignee.nome || group.assignee.email}
                </span>
              {/if}
              <span class="group-time" title="Tempo total do Companion nesta Tarefa">
                Tempo do Companion: {formatDuration(group.totalDurationSeconds)}
              </span>
            </div>
          </header>

          <ul class="captures">
            {#each group.screenshots as shot (shot.id)}
              <li class="capture">
                <a class="capture-link" href={screenshotContentUrl(shot.id)} target="_blank" rel="noopener">
                  <figure class="capture-figure">
                    <img
                      class="capture-image"
                      src={screenshotContentUrl(shot.id)}
                      alt={`Captura de ${group.assignee?.nome || group.assignee?.email || 'Desenvolvedor'} em ${formatCapturedAt(shot.capturedAt)}`}
                      loading="lazy"
                      decoding="async"
                    />
                    <figcaption class="capture-caption">
                      <span>{formatCapturedAt(shot.capturedAt)}</span>
                      {#if shot.monitorLabel}
                        <span class="capture-monitor">{shot.monitorLabel}</span>
                      {/if}
                    </figcaption>
                  </figure>
                </a>
              </li>
            {/each}
          </ul>
        </li>
      {/each}
    </ul>
  {/if}
</main>

<style>
  .auditoria-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
    max-width: 64rem;
    margin: 0 auto;
  }

  .page-header {
    display: grid;
    gap: 0.25rem;
  }

  .eyebrow {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.625rem/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
  }

  .subtitle {
    margin: 0;
    max-width: 40rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
  }

  .board-picker {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .board-option {
    border: 1px solid var(--border-default);
    border-radius: 999px;
    padding: 0.2rem 0.7rem;
    background: var(--surface-card);
    color: var(--text-muted);
    font: 600 0.74rem var(--app-font-display);
    text-decoration: none;
  }

  .board-option.active {
    border-color: var(--brand);
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .summary {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin: 0;
  }

  .summary-board {
    color: var(--text-muted);
    font: 700 0.78rem var(--app-font-display);
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.4rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 1.1rem;
    background: var(--surface-card);
  }

  .empty-state h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
  }

  .task-groups {
    display: grid;
    gap: 1rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .task-group {
    display: grid;
    gap: 0.6rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.9rem;
    background: var(--surface-card);
  }

  .group-header {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.4rem;
  }

  .group-title {
    display: flex;
    align-items: baseline;
    gap: 0.45rem;
  }

  .group-title h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 0.9rem var(--app-font-display);
  }

  .group-column {
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .group-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    color: var(--text-muted);
    font-size: 0.72rem;
  }

  .group-time {
    color: var(--brand-strong);
    font-weight: 700;
  }

  .captures {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(11rem, 1fr));
    gap: 0.6rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .capture-link {
    display: block;
    text-decoration: none;
  }

  .capture-figure {
    display: grid;
    gap: 0.3rem;
    margin: 0;
  }

  .capture-image {
    display: block;
    width: 100%;
    aspect-ratio: 16 / 9;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: var(--surface-strong);
    object-fit: cover;
  }

  .capture-caption {
    display: flex;
    justify-content: space-between;
    gap: 0.4rem;
    color: var(--text-muted);
    font-size: 0.68rem;
  }

  .capture-monitor {
    color: var(--text-subtle);
  }
</style>
