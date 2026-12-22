<script lang="ts">
  import { onMount, setContext } from "svelte";
  import { afterNavigate, goto } from "$app/navigation";
  import type { PageData } from "./$types";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import ActivityCard, {
    type ActivityBurstChild
  } from "#lib/components/social/ActivityCard/ActivityCard.svelte";
  import PostComposer from "#lib/components/social/PostComposer/PostComposer.svelte";
  import PostCard from "#lib/components/social/PostCard/PostCard.svelte";
  import {
    activityTargetHref,
    burstSummaryVerb,
    filterAtividadeByTab,
    groupAtividadeBursts,
    type ActivityBurstEntry,
    type ActivityItem,
    type ActivityTab
  } from "#lib/atividade.ts";
  import { createCommentDrafts, type CommentDrafts } from "#lib/comment-drafts.svelte.ts";
  import { HOVER_CARD_FOCUS_FALLBACK } from "#lib/hover-card.ts";
  import { legacyPostPermalink, mergeSocialFeed } from "#lib/social.ts";
  import { formatDateTime, formatDuration, formatRelativeTime } from "#lib/formatters.ts";

  let { data }: { data: PageData } = $props();

  let feedTabs = $state<HTMLElement>();
  setContext(HOVER_CARD_FOCUS_FALLBACK, () => {
    feedTabs?.querySelector<HTMLElement>('a[aria-current="page"]')?.focus();
  });

  const commentDrafts = new Map<string, CommentDrafts>();

  function draftsFor(participantId: string | null, postId: string): CommentDrafts {
    const key = JSON.stringify([participantId, postId]);
    let drafts = commentDrafts.get(key);
    if (!drafts) {
      drafts = createCommentDrafts();
      commentDrafts.set(key, drafts);
    }
    return drafts;
  }

  const tabs: { id: ActivityTab; label: string; href: string }[] = [
    { id: "tudo", label: "Tudo", href: "/?aba=tudo" },
    { id: "seguindo", label: "Seguindo", href: "/?aba=seguindo" },
    { id: "publicacoes", label: "Publicações", href: "/?aba=publicacoes" },
    { id: "entregas", label: "Entregas", href: "/?aba=entregas" },
    { id: "salvos", label: "Salvos", href: "/?aba=salvos" }
  ];

  afterNavigate(({ to }) => {
    if (!to) return;
    const href = legacyPostPermalink(to.url);
    if (href) void goto(href, { replaceState: true });
  });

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
  let activityFiltered = $derived(
    filterAtividadeByTab(
      allItems,
      activeTab,
      data.followingIds ?? [],
      data.currentUserId ?? null
    )
  );
  let activityEntries = $derived(groupAtividadeBursts(activityFiltered));
  let socialPosts = $derived(data.socialPosts ?? []);
  let feedEntries = $derived(mergeSocialFeed(socialPosts, activityEntries, activeTab));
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

{#snippet feedTimeline()}
  <section class="timeline" aria-label="Linha do tempo de Atividade">
    {#each feedEntries as entry (entry.id)}
      {#if entry.kind === "post"}
        {#key data.currentUserId}
          <PostCard post={entry.post} {now} drafts={draftsFor(data.currentUserId, entry.post.id)} />
        {/key}
      {:else if entry.entry.kind === "burst"}
        <ActivityCard
          id={entry.entry.id}
          actor={entry.entry.actorName}
          actorId={entry.entry.actorId}
          actorRole={entry.entry.actorRole}
          action={burstSummaryVerb(entry.entry)}
          target={entry.entry.boardTitle ?? "Projeto"}
          boardTitle={entry.entry.boardTitle}
          source={entry.entry.sourceLabel}
          sourceKind={entry.entry.source}
          sourceTone={entry.entry.sourceTone}
          time={formatRelativeTime(entry.entry.latestAt, now)}
          createdAt={entry.entry.latestAt}
          timeTitle={formatDateTime(entry.entry.latestAt)}
          burstItems={burstChildren(entry.entry)}
        />
      {:else}
        {@const item = entry.entry.item}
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
{/snippet}

<div class="feed-page">
  <header class="feed-topbar">
    <div class="feed-topbar-row">
      <h1 class="feed-title">Atividade</h1>
    </div>

    <nav bind:this={feedTabs} class="tabs" aria-label="Filtros do feed de Atividade">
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
    {#if data.linkedPost}
      <div class="linked-post-actions">
        <a class="cta" href="/?aba=publicacoes">Voltar ao feed</a>
      </div>
      {#if data.linkedPost.status === "visible"}
        {#key `${data.currentUserId}:${data.linkedPost.post.id}`}
          <PostCard
            post={data.linkedPost.post}
            {now}
            drafts={draftsFor(data.currentUserId, data.linkedPost.post.id)}
            linked
          />
        {/key}
      {:else}
        <section class="empty-state">
          <span class="empty-icon" aria-hidden="true">
            <Icon name="info" size={22} />
          </span>
          {#if data.linkedPost.status === "missing"}
            <h2>Publicação indisponível</h2>
            <p>Ela pode ter sido removida ou estar restrita a Membros do Projeto.</p>
          {:else}
            <h2>Não foi possível carregar a publicação</h2>
            <p>Tente abrir o link novamente em instantes.</p>
          {/if}
        </section>
      {/if}
    {:else}
      {@render regularFeed()}
    {/if}
  </div>
</div>

{#snippet regularFeed()}
    <PostComposer
      userName={data.user?.nome ?? "Você"}
      projetos={data.projetos ?? []}
    />

    {#if activeTab === "publicacoes" || activeTab === "salvos"}
      {#if data.socialUnavailable}
        <section class="empty-state" role="alert">
          <span class="empty-icon" aria-hidden="true">
            <Icon name="alert" size={22} />
          </span>
          <h2>Não foi possível carregar as publicações</h2>
          <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
        </section>
      {:else if data.socialInvalid}
        <section class="empty-state">
          <span class="empty-icon" aria-hidden="true">
            <Icon name="info" size={22} />
          </span>
          <h2>Resposta inesperada</h2>
          <p>
            Não foi possível ler as publicações recebidas. Recarregue a página para tentar
            novamente.
          </p>
        </section>
      {:else if feedEntries.length === 0}
        {#if activeTab === "salvos"}
          <section class="empty-state">
            <span class="empty-icon social" aria-hidden="true">
              <Icon name="bookmark" size={22} />
            </span>
            <h2>Você ainda não salvou publicações</h2>
            <p>
              Use <strong>Salvar</strong> em uma publicação para guardá-la aqui e ler quando
              quiser.
            </p>
            <div class="empty-actions">
              <a class="cta primary" href="/?aba=tudo">Explorar o feed</a>
            </div>
          </section>
        {:else}
          <section class="empty-state">
            <span class="empty-icon social" aria-hidden="true">
              <Icon name="sparkles" size={22} />
            </span>
            <h2>Nenhuma publicação ainda</h2>
            <p>
              Compartilhe uma novidade para iniciar a conversa.
            </p>
            <div class="empty-actions">
              <a class="cta" href="/?aba=tudo">Ver toda a Atividade</a>
            </div>
          </section>
        {/if}
      {:else}
        {@render feedTimeline()}
      {/if}
    {:else if activeTab === "entregas"}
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
          <p>
            Não foi possível ler os itens recebidos. Recarregue a página para tentar novamente.
          </p>
        </section>
      {:else if feedEntries.length === 0}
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
        {@render feedTimeline()}
      {/if}
    {:else}
      {#if data.unavailable}
        <div class="inline-alert" role="alert">
          <Icon name="alert" size={16} />
          <span>Não foi possível carregar os sinais dos Projetos agora.</span>
        </div>
      {:else if data.invalid}
        <div class="inline-alert">
          <Icon name="info" size={16} />
          <span>Resposta inesperada nos sinais dos Projetos.</span>
        </div>
      {/if}
      {#if data.socialUnavailable}
        <div class="inline-alert" role="alert">
          <Icon name="alert" size={16} />
          <span>Não foi possível carregar as publicações agora.</span>
        </div>
      {:else if data.socialInvalid}
        <div class="inline-alert">
          <Icon name="info" size={16} />
          <span>Resposta inesperada nas publicações.</span>
        </div>
      {/if}

      {#if feedEntries.length === 0}
        {#if !data.unavailable && !data.invalid && !data.socialUnavailable && !data.socialInvalid}
          {#if activeTab === "seguindo"}
            <section class="empty-state">
              <span class="empty-icon social" aria-hidden="true">
                <Icon name="users" size={22} />
              </span>
              <h2>Ninguém seguido com sinais por aqui</h2>
              <p>
                Siga colegas para acompanhar publicações, movimentações, entregas e registros de
                Ponto em um só lugar.
              </p>
              <div class="empty-actions">
                <a class="cta primary" href="/oportunidades">Explorar Oportunidades</a>
                <a class="cta" href="/perfil">Ver meu Currículo Vivo</a>
              </div>
            </section>
          {:else}
            <section class="empty-state">
              <span class="empty-icon" aria-hidden="true">
                <Icon name="sparkles" size={22} />
              </span>
              <h2>Tudo tranquilo por enquanto</h2>
              <p>
                Publique uma novidade ou aguarde quando alguém criar ou concluir uma Tarefa,
                iniciar o Ponto ou trabalhar no Companion.
              </p>
              <div class="empty-actions">
                <a class="cta primary" href="/oportunidades">Descobrir Projetos</a>
              </div>
            </section>
          {/if}
        {/if}
      {:else}
        {@render feedTimeline()}
      {/if}
    {/if}
{/snippet}

<style>
  .feed-page {
    display: flex;
    flex-direction: column;
    width: 100%;
    margin: 0 auto;
    min-height: 100%;
    border-inline: 1px solid var(--divider-hairline);
    background: var(--surface-card);
  }

  .feed-topbar {
    position: sticky;
    top: var(--mobile-header-height, 0px);
    z-index: 10;
    background: var(--surface-glass);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--divider-hairline);
    padding: 1rem 1.25rem 0;
  }

  .feed-topbar-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-bottom: 0.65rem;
  }

  .feed-title {
    margin: 0;
    color: var(--text-strong);
    font: 800 var(--text-size-xl)/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
    text-wrap: balance;
  }

  .tabs {
    display: flex;
    align-items: center;
    gap: 0.15rem;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .tabs::-webkit-scrollbar {
    display: none;
  }

  .tab {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex: 0 0 auto;
    padding: 0.55rem 0.8rem 0.72rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm)/1.2 var(--app-font-display);
    text-decoration: none;
    white-space: nowrap;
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
    outline: 2px solid var(--border-focus);
    outline-offset: -2px;
  }

  .tab.active {
    color: var(--text-strong);
    font-weight: 700;
  }

  .tab.active::after {
    content: "";
    position: absolute;
    left: 0.6rem;
    right: 0.6rem;
    bottom: 0;
    height: 2.5px;
    border-radius: 999px 999px 0 0;
    background: var(--social-accent);
  }

  .feed-body {
    flex: 1 1 auto;
  }

  .linked-post-actions {
    padding: 0.75rem 1rem;
    border-bottom: 1px solid var(--divider-hairline);
  }

  .timeline {
    display: flex;
    flex-direction: column;
  }

  .inline-alert {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin: 0.85rem 1rem 0;
    padding: 0.65rem 0.85rem;
    border: 1px solid var(--alert-danger-border);
    border-radius: var(--app-radius-sm);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
    font-size: var(--text-size-xs);
    line-height: 1.4;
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

  .empty-state strong {
    color: var(--text-strong);
    font-weight: 600;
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

    .tabs {
      flex-wrap: wrap;
      gap: 0;
    }

    .tab {
      padding: 0.55rem 0.55rem 0.7rem;
      font-size: 0.78rem;
    }

    .empty-state {
      margin: 1.25rem 0.75rem;
    }

    .inline-alert {
      margin: 0.75rem 0.75rem 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .tab,
    .cta {
      transition: none;
    }
  }
</style>
