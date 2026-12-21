<script lang="ts">
  import { onMount } from "svelte";
  import type { PageData } from "./$types";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import ActivityCard, {
    type ActivityBurstChild
  } from "#lib/components/social/ActivityCard/ActivityCard.svelte";
  import {
    activityTargetHref,
    burstSummaryVerb,
    filterAtividadeByTab,
    groupAtividadeBursts,
    type ActivityBurstEntry,
    type ActivityItem,
    type ActivityTab
  } from "#lib/atividade.ts";
  import { formatDateTime, formatDuration, formatRelativeTime } from "#lib/formatters.ts";

  let { data }: { data: PageData } = $props();

  const tabs: { id: ActivityTab; label: string; href: string }[] = [
    { id: "tudo", label: "Tudo", href: "/?aba=tudo" },
    { id: "seguindo", label: "Seguindo", href: "/?aba=seguindo" },
    { id: "entregas", label: "Entregas", href: "/?aba=entregas" }
  ];

  // Mantém SSR e hidratação determinísticos com serverNow; atualiza após montagem.
  let now = $state<number>(Date.now());
  $effect(() => {
    now = data.serverNow;
  });

  onMount(() => {
    now = Date.now();
    const timer = window.setInterval(() => {
      now = Date.now();
    }, 60_000);
    return () => window.clearInterval(timer);
  });

  let activeTab = $derived<ActivityTab>(data.activeTab ?? "tudo");
  let allItems = $derived<ActivityItem[]>(data.atividade ?? []);
  let filteredItems = $derived(
    filterAtividadeByTab(allItems, activeTab, data.followingIds ?? [], data.currentUserId ?? null)
  );
  let entries = $derived(groupAtividadeBursts(filteredItems));

  function targetLabel(item: ActivityItem): string {
    return item.target ?? item.boardTitle ?? "Projeto";
  }

  function itemHref(item: ActivityItem): string | null {
    return item.targetHref ?? activityTargetHref(item);
  }

  function targetLinkLabel(item: ActivityItem): string {
    return item.taskId || item.taskTitle ? "Abrir Tarefa" : "Abrir Projeto";
  }

  function durationLabel(item: ActivityItem): string | null {
    if (item.durationSeconds === null) return null;
    if (item.source === "ponto" || item.source === "companion") {
      return formatDuration(item.durationSeconds);
    }
    return null;
  }

  function actionLabel(item: ActivityItem): string {
    if (item.source === "companion" && item.durationSeconds !== null) {
      return "registrou sessão no Companion";
    }
    if (item.source === "ponto" && item.durationSeconds !== null) {
      return "registrou Ponto";
    }
    return item.verb;
  }

  function burstChildren(entry: ActivityBurstEntry): ActivityBurstChild[] {
    return entry.items.map((child) => ({
      id: child.id,
      label: targetLabel(child),
      time: formatRelativeTime(child.createdAt, now),
      createdAt: child.createdAt,
      duration: durationLabel(child),
      href: itemHref(child)
    }));
  }
</script>

<svelte:head>
  <title>Atividade | UniLaunch</title>
  <meta name="description" content="Timeline de Atividade dos seus Projetos na UniLaunch." />
</svelte:head>

<div class="feed-page">
  <header class="feed-topbar">
    <h1 class="feed-title">Atividade</h1>

    <nav class="tabs" aria-label="Filtros do feed de Atividade">
      {#each tabs as tab (tab.id)}
        <a
          class="tab"
          class:active={activeTab === tab.id}
          href={tab.href}
          aria-current={activeTab === tab.id ? "page" : undefined}
        >
          <span>{tab.label}</span>
        </a>
      {/each}
    </nav>
  </header>

  <div class="feed-body">
    {#if data.unavailable}
      <section class="empty-state" role="alert">
        <span class="empty-icon" aria-hidden="true">
          <Icon name="alert" size={22} />
        </span>
        <h2>Não foi possível carregar a Atividade</h2>
        <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
      </section>
    {:else if data.invalid}
      <section class="empty-state">
        <span class="empty-icon" aria-hidden="true">
          <Icon name="info" size={22} />
        </span>
        <h2>Resposta inesperada</h2>
        <p>Não foi possível ler os itens recebidos. Recarregue a página para tentar novamente.</p>
      </section>
    {:else if entries.length === 0}
      {#if activeTab === "seguindo"}
        <section class="empty-state">
          <span class="empty-icon social" aria-hidden="true">
            <Icon name="users" size={22} />
          </span>
          <h2>Ninguém seguido com sinais por aqui</h2>
          <p>
            Siga colegas para acompanhar movimentações, entregas e registros de Ponto em um só
            lugar.
          </p>
          <div class="empty-actions">
            <a class="cta primary" href="/oportunidades">Explorar Oportunidades</a>
            <a class="cta" href="/perfil">Ver meu Currículo Vivo</a>
          </div>
        </section>
      {:else if activeTab === "entregas"}
        <section class="empty-state">
          <span class="empty-icon success" aria-hidden="true">
            <Icon name="circle-check" size={22} />
          </span>
          <h2>Nenhuma entrega concluída ainda</h2>
          <p>Assim que uma Tarefa for movida para Concluído nos seus Projetos, ela aparece aqui.</p>
          <div class="empty-actions">
            <a class="cta" href="/?aba=tudo">Ver toda a Atividade</a>
          </div>
        </section>
      {:else}
        <section class="empty-state">
          <span class="empty-icon" aria-hidden="true">
            <Icon name="sparkles" size={22} />
          </span>
          <h2>Tudo tranquilo por enquanto</h2>
          <p>
            Quando alguém criar ou concluir uma Tarefa, iniciar o Ponto ou trabalhar no Companion,
            a timeline ganha vida aqui.
          </p>
          <div class="empty-actions">
            <a class="cta primary" href="/oportunidades">Descobrir Projetos</a>
          </div>
        </section>
      {/if}
    {:else}
      <section class="timeline" aria-label="Linha do tempo de Atividade">
        {#each entries as entry (entry.id)}
          {#if entry.kind === "burst"}
            <ActivityCard
              id={entry.id}
              actor={entry.actorName}
              actorId={entry.actorId}
              actorRole={entry.actorRole}
              action={burstSummaryVerb(entry)}
              target={entry.boardTitle ?? "Projeto"}
              boardTitle={entry.boardTitle}
              source={entry.sourceLabel}
              sourceKind={entry.source}
              sourceTone={entry.sourceTone}
              time={formatRelativeTime(entry.latestAt, now)}
              createdAt={entry.latestAt}
              timeTitle={formatDateTime(entry.latestAt)}
              burstItems={burstChildren(entry)}
            />
          {:else}
            {@const item = entry.item}
            <ActivityCard
              id={item.id}
              actor={item.actorName}
              actorId={item.actorId}
              actorRole={item.actorRole}
              action={actionLabel(item)}
              target={targetLabel(item)}
              boardTitle={item.boardTitle}
              source={item.sourceLabel}
              sourceKind={item.source}
              sourceTone={item.sourceTone}
              time={formatRelativeTime(item.createdAt, now)}
              createdAt={item.createdAt}
              timeTitle={formatDateTime(item.createdAt)}
              duration={durationLabel(item)}
              isDelivery={item.isDelivery}
              href={itemHref(item)}
              hrefLabel={targetLinkLabel(item)}
            />
          {/if}
        {/each}
      </section>
    {/if}
  </div>
</div>

<style>
  .feed-page {
    display: flex;
    flex-direction: column;
    max-width: 42rem;
    width: 100%;
    margin: 0 auto;
    min-height: 100%;
  }

  .feed-topbar {
    position: sticky;
    top: 0;
    z-index: 10;
    background: var(--surface-glass);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--divider-hairline);
    padding: 0.9rem 1rem 0;
  }

  .feed-title {
    margin: 0 0 0.65rem;
    color: var(--text-strong);
    font: 800 var(--text-size-xl)/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
  }

  .tabs {
    display: flex;
    align-items: center;
    gap: 0.25rem;
  }

  .tab {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0.55rem 0.9rem 0.72rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm)/1.2 var(--app-font-display);
    text-decoration: none;
    border-radius: var(--app-radius-sm) var(--app-radius-sm) 0 0;
    transition:
      color 0.14s ease,
      background-color 0.14s ease;
  }

  .tab:hover {
    color: var(--text-strong);
    background: color-mix(in srgb, var(--surface-hover) 60%, transparent);
  }

  .tab:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .tab.active {
    color: var(--text-strong);
    font-weight: 700;
  }

  .tab.active::after {
    content: "";
    position: absolute;
    left: 0.75rem;
    right: 0.75rem;
    bottom: 0;
    height: 2.5px;
    border-radius: 999px 999px 0 0;
    background: var(--social-accent);
  }

  .feed-body {
    flex: 1 1 auto;
  }

  .timeline {
    display: flex;
    flex-direction: column;
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.55rem;
    margin: 2rem 1rem;
    padding: 1.5rem 1.35rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-card);
  }

  .empty-icon {
    display: grid;
    place-items: center;
    width: 2.5rem;
    height: 2.5rem;
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    color: var(--text-muted);
  }

  .empty-icon.social {
    background: var(--social-accent-soft);
    color: var(--social-accent);
  }

  .empty-icon.success {
    background: var(--state-success-soft);
    color: var(--state-success);
  }

  .empty-state h2 {
    margin: 0.15rem 0 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg)/1.3 var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .empty-state p {
    margin: 0;
    max-width: 34rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: var(--leading-body);
  }

  .empty-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    margin-top: 0.4rem;
  }

  .cta {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 0.5rem 0.95rem;
    border: 1px solid var(--border-default);
    border-radius: 999px;
    background: var(--surface-soft);
    color: var(--text-strong);
    font: 600 var(--text-size-xs)/1.3 var(--app-font-display);
    text-decoration: none;
    transition:
      background-color 0.14s ease,
      border-color 0.14s ease;
  }

  .cta:hover {
    background: var(--surface-hover);
    border-color: var(--border-strong);
  }

  .cta.primary {
    background: var(--brand);
    border-color: var(--brand);
    color: var(--brand-fg);
  }

  .cta.primary:hover {
    background: var(--brand-strong);
    border-color: var(--brand-strong);
  }

  .cta:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  @media (max-width: 640px) {
    .feed-topbar {
      padding: 0.75rem 0.75rem 0;
    }

    .tab {
      flex: 1 1 0;
      padding: 0.55rem 0.5rem 0.7rem;
    }

    .empty-state {
      margin: 1.25rem 0.75rem;
    }
  }
</style>
