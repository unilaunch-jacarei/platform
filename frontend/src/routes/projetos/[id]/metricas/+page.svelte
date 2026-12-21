<script lang="ts">
  import type { PageData } from './$types';
  import ProjectCard from '#lib/components/social/ProjectCard/ProjectCard.svelte';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import { formatCicloJornada } from '#lib/projeto.ts';
  import { sectionTabHref } from '#lib/shell.ts';
  import { formatDuration } from '#lib/atividade.ts';

  let { data }: { data: PageData } = $props();

  let projeto = $derived(data.projeto);
  let columns = $derived(projeto?.columns ?? []);
  let ciclo = $derived(formatCicloJornada(projeto?.state));
  // Tempo do Companion por Tarefa: ainda não há agregação no backend (fica
  // para o ticket das Métricas). Não inventamos números.
  let companionTime = null as { totalDurationSeconds: number } | null;
</script>

<svelte:head>
  <title>{projeto ? `${projeto.title} — Métricas` : 'Métricas'} | UniLaunch</title>
  <meta name="description" content="Métricas do Projeto na UniLaunch." />
</svelte:head>

<main class="metricas-page">
  {#if data.unavailable}
    <section class="empty-state">
      <h1>Não foi possível carregar</h1>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if data.notFound || !projeto}
    <section class="empty-state">
      <h1>Projeto não encontrado</h1>
      <p>
        Este Projeto não existe ou você não participa dele. Escolha outro Projeto no menu ao
        lado.
      </p>
    </section>
  {:else}
    <header class="project-header">
      <div class="project-title">
        <p class="eyebrow">
          <a href="/">Início</a> <span aria-hidden="true">/</span> Projeto
        </p>
        <h1>{projeto.title}</h1>
        {#if projeto.description}
          <p class="description">{projeto.description}</p>
        {/if}
      </div>

      <nav class="section-tabs" aria-label="Seções do Projeto">
        <a href={sectionTabHref(projeto.id, 'quadro')} class="tab">Quadro</a>
        <a
          href={sectionTabHref(projeto.id, 'metricas')}
          class="tab active"
          aria-current="page"
        >
          Métricas
        </a>
      </nav>
    </header>

    <section class="summary-grid" aria-label="Resumo do Projeto">
      <ProjectCard
        title={projeto.title}
        description={projeto.description ?? undefined}
        status={ciclo.label}
        statusTone={ciclo.tone}
        progress={projeto.progress}
        members={projeto.members.map((member) => member.label)}
      />

      <dl class="stats">
        <div>
          <dt>Progresso</dt>
          <dd>{projeto.progress}%</dd>
        </div>
        <div>
          <dt>Entregas</dt>
          <dd>{projeto.doneCount} de {projeto.taskCount}</dd>
        </div>
        <div>
          <dt>Membros</dt>
          <dd>{projeto.members.length}</dd>
        </div>
        <div>
          <dt>Estado do Projeto</dt>
          <dd>{ciclo.label}</dd>
        </div>
      </dl>
    </section>

    <section class="panel" aria-labelledby="tarefas-por-coluna">
      <h2 id="tarefas-por-coluna">Tarefas por coluna</h2>
      {#if columns.length === 0}
        <p class="empty">O Quadro deste Projeto ainda não possui colunas.</p>
      {:else}
        <div class="column-bars">
          {#each columns as column (column.id)}
            {@const total = projeto.taskCount}
            {@const share = total ? Math.round((column.tasks.length / total) * 100) : 0}
            <div class="bar-row">
              <span class="bar-label">{column.name}</span>
              <div class="bar-track" aria-hidden="true">
                <i style={`width: ${share}%`}></i>
              </div>
              <span class="bar-value">{column.tasks.length}</span>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <section class="panel" aria-labelledby="tempo-companion">
      <h2 id="tempo-companion">Tempo do Companion por Tarefa</h2>
      {#if companionTime}
        <p class="panel-value">{formatDuration(companionTime.totalDurationSeconds)}</p>
      {:else}
        <div class="neutral">
          <Chip tone="neutral">Fonte: Companion</Chip>
          <p>
            O tempo do Companion por Tarefa ainda não está disponível neste Projeto. O Ponto é
            registrado separadamente e nunca é somado ao tempo do Companion.
          </p>
        </div>
      {/if}
    </section>
  {/if}
</main>

<style>
  .metricas-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
  }

  .project-header {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .eyebrow {
    margin: 0 0 0.2rem;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .eyebrow a {
    color: var(--text-muted);
    text-decoration: none;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.45rem var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .description {
    margin: 0.2rem 0 0;
    max-width: 34rem;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .section-tabs {
    display: inline-flex;
    gap: 0.25rem;
    border: 1px solid var(--border-default);
    border-radius: 0.85rem;
    padding: 0.2rem;
    background: var(--surface-panel);
  }

  .tab {
    border-radius: 0.65rem;
    padding: 0.4rem 0.75rem;
    color: var(--text-muted);
    font: 700 0.76rem var(--app-font-display);
    text-decoration: none;
  }

  .tab:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .tab.active {
    background: var(--rail-active);
    color: var(--rail-active-fg);
  }

  .summary-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
    gap: 0.75rem;
  }

  .stats {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.6rem;
    margin: 0;
  }

  .stats div {
    display: grid;
    gap: 0.2rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.75rem;
    background: var(--surface-card);
  }

  dt {
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  dd {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.05rem var(--app-font-display);
  }

  .panel {
    display: grid;
    gap: 0.6rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 0.9rem;
    background: var(--surface-card);
  }

  .panel h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .column-bars {
    display: grid;
    gap: 0.5rem;
  }

  .bar-row {
    display: grid;
    grid-template-columns: 7rem minmax(0, 1fr) 2rem;
    align-items: center;
    gap: 0.6rem;
  }

  .bar-label {
    overflow: hidden;
    color: var(--text-body);
    font-size: 0.76rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .bar-track {
    height: 0.4rem;
    overflow: hidden;
    border-radius: 1rem;
    background: var(--project-progress-track);
  }

  .bar-track i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--project-progress-bar);
  }

  .bar-value {
    color: var(--text-strong);
    font-size: 0.76rem;
    font-weight: 700;
    text-align: right;
  }

  .neutral {
    display: grid;
    gap: 0.5rem;
  }

  .neutral p {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.78rem;
    line-height: 1.5;
  }

  .panel-value {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.2rem var(--app-font-display);
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.78rem;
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

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  @media (max-width: 900px) {
    .summary-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
