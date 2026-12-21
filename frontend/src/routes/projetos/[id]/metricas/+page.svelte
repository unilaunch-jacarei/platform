<script lang="ts">
  import type { PageData } from './$types';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import ProjetoHeader from '#lib/components/social/ProjetoHeader/ProjetoHeader.svelte';
  import { roleForProjeto } from '#lib/projeto.ts';
  import { formatDuration } from '#lib/atividade.ts';
  import {
    buildEntregaRowsByMember,
    buildFunnelSteps,
    type BoardCompanionTime
  } from '#lib/metricas.ts';

  let { data }: { data: PageData } = $props();

  let projeto = $derived(data.projeto);
  let role = $derived(projeto ? roleForProjeto(projeto, data.userId ?? null) : null);
  let columns = $derived(projeto?.columns ?? []);
  let companionTime = $derived<BoardCompanionTime | null>(data.companionTime ?? null);
  let entregaRows = $derived(projeto ? buildEntregaRowsByMember(projeto) : []);
  let funnelSteps = $derived(buildFunnelSteps(data.candidaturas ?? []));
  let candidatos = $derived(data.candidatos ?? []);
  let tarefasPorColuna = $derived(
    columns.map((column) => ({
      id: column.id,
      name: column.name,
      count: column.tasks.length,
      share: projeto?.taskCount
        ? Math.round((column.tasks.length / projeto.taskCount) * 100)
        : 0
    }))
  );

  const STATUS_LABELS: Record<string, string> = {
    pendente: 'Aguardando análise',
    selecionada: 'Selecionada',
    rejeitada: 'Rejeitada'
  };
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
    <ProjetoHeader projeto={projeto} active="metricas" {role} />

    <section class="summary-grid" aria-label="Progresso do Projeto">
      <dl class="stats">
        <div>
          <dt>Progresso</dt>
          <dd>{projeto.progress}%</dd>
          <span class="source">Fonte: Quadro (Tarefas concluídas)</span>
        </div>
        <div>
          <dt>Entregas</dt>
          <dd>{projeto.doneCount} de {projeto.taskCount}</dd>
          <span class="source">Fonte: Quadro (coluna Concluído)</span>
        </div>
        <div>
          <dt>Membros do Projeto</dt>
          <dd>{projeto.members.length}</dd>
          <span class="source">Fonte: Time do Projeto</span>
        </div>
        <div>
          <dt>Tempo do Companion</dt>
          <dd>
            {companionTime ? formatDuration(companionTime.totalDurationSeconds) : '—'}
          </dd>
          <span class="source">Fonte: Companion (nunca somado ao Ponto)</span>
        </div>
      </dl>
    </section>

    <section class="panel" aria-labelledby="entregas-membro">
      <h2 id="entregas-membro">Entregas por Membro do Projeto</h2>
      <p class="source-line">Fonte: Quadro — Tarefas concluídas por responsável.</p>
      {#if entregaRows.length === 0}
        <p class="empty">O Quadro deste Projeto ainda não possui Tarefas.</p>
      {:else}
        <div class="member-bars">
          {#each entregaRows as row (row.userId ?? 'sem-responsavel')}
            <div class="bar-row">
              <span class="bar-label">{row.label}</span>
              <div class="bar-track" aria-hidden="true">
                <i style={`width: ${row.progress}%`}></i>
              </div>
              <span class="bar-value">
                {row.doneCount}/{row.taskCount}
              </span>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <section class="panel" aria-labelledby="tarefas-por-coluna">
      <h2 id="tarefas-por-coluna">Tarefas por coluna</h2>
      <p class="source-line">Fonte: Quadro — distribuição das Tarefas por coluna.</p>
      {#if tarefasPorColuna.length === 0}
        <p class="empty">O Quadro deste Projeto ainda não possui colunas.</p>
      {:else}
        <div class="column-bars">
          {#each tarefasPorColuna as column (column.id)}
            <div class="bar-row">
              <span class="bar-label">{column.name}</span>
              <div class="bar-track" aria-hidden="true">
                <i style={`width: ${column.share}%`}></i>
              </div>
              <span class="bar-value">{column.count}</span>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    {#if funnelSteps.length > 0}
      <section class="panel" aria-labelledby="funil-candidaturas">
        <h2 id="funil-candidaturas">Funil de Candidaturas</h2>
        <p class="source-line">Fonte: Contratação — Candidaturas recebidas nas Vagas do Projeto.</p>
        <ol class="funnel">
          {#each funnelSteps as step (step.key)}
            <li>
              <Chip tone={step.tone}>{step.label}</Chip>
              <strong>{step.count}</strong>
            </li>
          {/each}
        </ol>
        {#if candidatos.length > 0}
          <ul class="candidates">
            {#each candidatos as candidato (candidato.candidaturaId)}
              <li>
                <span class="candidate-name">{candidato.candidateLabel}</span>
                {#if candidato.vagaTitulo}
                  <span class="candidate-vaga">Vaga: {candidato.vagaTitulo}</span>
                {/if}
                <Chip
                  tone={candidato.status === 'selecionada'
                    ? 'success'
                    : candidato.status === 'rejeitada'
                      ? 'danger'
                      : 'warning'}
                >
                  {STATUS_LABELS[candidato.status] ?? candidato.status}
                </Chip>
              </li>
            {/each}
          </ul>
        {/if}
      </section>
    {/if}

    <section class="panel" aria-labelledby="tempo-companion">
      <h2 id="tempo-companion">Tempo do Companion por Tarefa</h2>
      <p class="source-line">
        Fonte: <strong>Companion</strong> — sessões por Tarefa. O Ponto é registrado por Projeto
        e nunca é somado a este tempo.
      </p>
      {#if companionTime && companionTime.tasks.length > 0}
        <ul class="companion-list">
          {#each companionTime.tasks as item (item.taskId ?? `removed-${item.taskTitle}`)}
            <li>
              <span class="companion-title">{item.taskTitle}</span>
              {#if item.columnName}
                <span class="companion-column">{item.columnName}</span>
              {/if}
              <span class="companion-value">{formatDuration(item.durationSeconds)}</span>
            </li>
          {/each}
        </ul>
        <p class="total-line">
          Total do Companion no Projeto:
          <strong>{formatDuration(companionTime.totalDurationSeconds)}</strong>
          <span class="chip-note">(fonte: Companion)</span>
        </p>
      {:else}
        <div class="neutral">
          <Chip tone="neutral">Fonte: Companion</Chip>
          <p>
            O Companion ainda não registrou sessões neste Projeto. O Ponto é registrado
            separadamente e nunca é somado ao tempo do Companion.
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

  .summary-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.75rem;
  }

  .stats {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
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

  .source {
    color: var(--text-subtle);
    font-size: 0.66rem;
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

  .source-line {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.7rem;
  }

  .source-line strong {
    color: var(--text-body);
  }

  .member-bars,
  .column-bars {
    display: grid;
    gap: 0.5rem;
  }

  .bar-row {
    display: grid;
    grid-template-columns: 8rem minmax(0, 1fr) 3rem;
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

  .funnel {
    display: grid;
    gap: 0.4rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .funnel li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    border: 1px solid var(--border-subtle);
    border-radius: 0.7rem;
    padding: 0.45rem 0.6rem;
    background: var(--surface-soft);
  }

  .funnel strong {
    color: var(--text-strong);
    font: 800 0.9rem var(--app-font-display);
  }

  .candidates {
    display: grid;
    gap: 0.35rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .candidates li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.76rem;
  }

  .candidate-name {
    color: var(--text-strong);
    font-weight: 700;
  }

  .candidate-vaga {
    color: var(--text-muted);
  }

  .companion-list {
    display: grid;
    gap: 0.4rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .companion-list li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: 0.7rem;
    padding: 0.45rem 0.6rem;
    background: var(--surface-soft);
  }

  .companion-title {
    overflow: hidden;
    color: var(--text-body);
    font-size: 0.78rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .companion-column {
    color: var(--text-subtle);
    font-size: 0.68rem;
  }

  .companion-value {
    color: var(--text-strong);
    font: 800 0.78rem var(--app-font-display);
  }

  .total-line {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.76rem;
  }

  .total-line strong {
    color: var(--text-strong);
  }

  .chip-note {
    color: var(--text-subtle);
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

  @media (max-width: 1100px) {
    .stats {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (max-width: 900px) {
    .bar-row {
      grid-template-columns: 6rem minmax(0, 1fr) 2.5rem;
    }
  }
</style>
