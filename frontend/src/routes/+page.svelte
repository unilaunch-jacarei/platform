<script lang="ts">
  import type { PageData } from './$types';
  import ActivityCard from '#lib/components/social/ActivityCard/ActivityCard.svelte';
  import { formatDuration, formatRelativeTime, type ActivityItem } from '#lib/atividade.ts';

  let { data }: { data: PageData } = $props();

  let items = $derived(data.atividade ?? []);

  function timeLabel(item: ActivityItem) {
    return formatRelativeTime(item.createdAt);
  }

  function targetLabel(item: ActivityItem) {
    return item.target ?? item.boardTitle ?? 'Projeto';
  }

  function targetHref(item: ActivityItem) {
    if (item.source === 'projeto' || item.source === 'companion') {
      return item.boardId ? `/projetos/${item.boardId}${item.taskTitle ? '/quadro' : ''}` : null;
    }
    return item.boardId ? `/projetos/${item.boardId}` : null;
  }

  function actionLabel(item: ActivityItem) {
    if (item.source === 'companion' && item.durationSeconds !== null) {
      return `trabalhou por ${formatDuration(item.durationSeconds)} na Tarefa`;
    }
    if (item.source === 'ponto' && item.durationSeconds !== null) {
      return `registrou Ponto de ${formatDuration(item.durationSeconds)} no Projeto`;
    }
    return item.verb;
  }
</script>

<svelte:head>
  <title>Atividade | UniLaunch</title>
  <meta name="description" content="Feed de Atividade dos seus Projetos na UniLaunch." />
</svelte:head>

<main class="feed-page">
  <header class="feed-header">
    <p class="eyebrow">Sinais reais dos seus Projetos</p>
    <h1>Atividade</h1>
    <p class="subtitle">
      Entregas, movimentações, Ponto e tempo do Companion — cada sinal com a sua fonte
      rotulada, sem somar Ponto e Companion.
    </p>
  </header>

  {#if data.unavailable}
    <section class="empty-state" role="alert">
      <h2>Não foi possível carregar a Atividade</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if data.invalid}
    <section class="empty-state">
      <h2>Resposta inesperada</h2>
      <p>Não foi possível interpretar a Atividade recebida. Recarregue a página.</p>
    </section>
  {:else if items.length === 0}
    <section class="empty-state">
      <h2>Nenhuma Atividade ainda</h2>
      <p>
        Quando houver uma Tarefa movimentada, uma entrega, um registro de Ponto ou uma sessão do
        Companion nos seus Projetos, o sinal aparece aqui.
      </p>
    </section>
  {:else}
    <section class="feed" aria-label="Feed de Atividade">
      {#each items as item (item.id)}
        {@const href = targetHref(item)}
        <div class="feed-item">
          <ActivityCard
            actor={item.actorName}
            action={actionLabel(item)}
            target={targetLabel(item)}
            source={item.sourceLabel}
            sourceTone={item.sourceTone}
            time={timeLabel(item)}
          />
          {#if href}
            <a class="entity-link" href={href} aria-label={`Abrir ${targetLabel(item)}`}>
              Abrir {item.source === 'ponto' ? 'Projeto' : 'entidade'} →
            </a>
          {:else}
            <span class="entity-target">{targetLabel(item)}</span>
          {/if}
        </div>
      {/each}
    </section>
  {/if}
</main>

<style>
  .feed-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
  }

  .feed-header {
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
    font: 800 1.45rem var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .subtitle {
    margin: 0;
    max-width: 38rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
  }

  .feed {
    display: grid;
    gap: 0.6rem;
  }

  .feed-item {
    display: grid;
    gap: 0.35rem;
  }

  .entity-link {
    justify-self: start;
    color: var(--brand-strong);
    font: 700 0.72rem var(--app-font-display);
    text-decoration: none;
  }

  .entity-link:hover {
    text-decoration: underline;
  }

  .entity-target {
    color: var(--text-subtle);
    font-size: 0.72rem;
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
</style>
