<script lang="ts">
  import Icon, { type IconName } from "../../atoms/Icon/Icon.svelte";
  import Avatar from "../Avatar/Avatar.svelte";
  import Chip, { type ChipTone } from "../Chip/Chip.svelte";
  import ProfileHoverCard from "../ProfileHoverCard/ProfileHoverCard.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";

  export type ActivityBurstChild = {
    id: string;
    label: string;
    time: string;
    createdAt?: string;
    duration?: string | null;
    href?: string | null;
  };

  type ActivityCardProps = {
    /** Nome de quem gerou a Atividade. */
    actor: string;
    /** Identificador do autor para vincular ao Currículo Vivo (`/pessoas/{id}`). */
    actorId?: string | null;
    /** Papel de conta do autor exibido em chip discreto. */
    actorRole?: PapelConta | null;
    /** Ação (ex.: "concluiu a Tarefa", "criou 3 Tarefas"). */
    action: string;
    /** Entidade/alvo da ação (ex.: "Configurar deploy"). */
    target: string;
    /** Nome do Projeto quando diferente do alvo principal. */
    boardTitle?: string | null;
    /** Rótulo da fonte do sinal (Projeto, Ponto, Companion). */
    source: string;
    sourceKind?: "projeto" | "ponto" | "companion";
    sourceTone?: ChipTone;
    /** Tempo relativo formatado (ex.: "há 5 min"). */
    time: string;
    /** Data ISO para `<time datetime>`. */
    createdAt?: string | null;
    /** Data/hora legível exibida no tooltip do horário. */
    timeTitle?: string | null;
    /** Duração formatada para sinais de Ponto ou Companion. */
    duration?: string | null;
    /** Marca visual discreta para entregas concluídas. */
    isDelivery?: boolean;
    /** Destino clicável do mini-embed (a Tarefa `?tarefa={id}` ou o Projeto). */
    href?: string | null;
    /** Rótulo curto do destino (ex.: "Abrir Tarefa", "Abrir Projeto"). */
    hrefLabel?: string;
    /** Itens agrupados em rajada (quando houver 2+ eventos semelhantes). */
    burstItems?: ActivityBurstChild[];
    /** Identificador único opcional para `aria-controls` da rajada. */
    id?: string;
    class?: string;
  };

  let {
    actor,
    actorId = null,
    actorRole = null,
    action,
    target,
    boardTitle = null,
    source,
    sourceKind = "projeto",
    sourceTone = "neutral",
    time,
    createdAt = null,
    timeTitle = null,
    duration = null,
    isDelivery = false,
    href = null,
    hrefLabel = "Abrir",
    burstItems = [],
    id,
    class: className = ""
  }: ActivityCardProps = $props();

  let expanded = $state(false);
  let fallbackId = $props.id();
  let panelId = $derived(`burst-${id ?? fallbackId}`);
  let isBurst = $derived(burstItems.length > 0);
  let profileHref = $derived(actorId ? `/pessoas/${encodeURIComponent(actorId)}` : null);
  let roleLabel = $derived(actorRole ? papelContaLabel(actorRole) : null);
  let showProjectMeta = $derived(Boolean(boardTitle && boardTitle !== target));

  let embedIcon = $derived.by<IconName>(() => {
    if (sourceKind === "ponto") return "clock";
    if (sourceKind === "companion") return "laptop";
    if (isDelivery) return "circle-check";
    return "board";
  });
</script>

<article class="activity-item {className}">
  <div class="avatar-col">
    {#if profileHref}
      <ProfileHoverCard usuarioId={actorId ?? ""} nome={actor}>
        <a class="avatar-link" href={profileHref} aria-label={`Ver Currículo Vivo de ${actor}`}>
          <Avatar name={actor} size="md" decorative={true} />
        </a>
      </ProfileHoverCard>
    {:else}
      <Avatar name={actor} size="md" decorative={true} />
    {/if}
  </div>

  <div class="content">
    <header class="meta-header">
      <div class="author-row">
        {#if profileHref}
          <ProfileHoverCard usuarioId={actorId ?? ""} nome={actor}>
            <a class="author-link" href={profileHref}>{actor}</a>
          </ProfileHoverCard>
        {:else}
          <strong class="author-name">{actor}</strong>
        {/if}

        {#if roleLabel}
          <Chip tone="neutral" class="role-chip">{roleLabel}</Chip>
        {/if}

        <span class="dot" aria-hidden="true">·</span>

        <time class="time" datetime={createdAt ?? undefined} title={timeTitle ?? undefined}>
          {time}
        </time>
      </div>
    </header>

    <p class="action-line">
      <span>{action}</span>
      {#if isBurst && boardTitle}
        <span class="inline-context">em <strong>{boardTitle}</strong></span>
      {/if}
    </p>

    {#if isBurst}
      <div class="burst-controls">
        <Chip tone={sourceTone}>{source}</Chip>
        <button
          type="button"
          class="burst-toggle"
          aria-expanded={expanded}
          aria-controls={panelId}
          onclick={() => (expanded = !expanded)}
        >
          <span>{expanded ? "Recolher" : `Ver ${burstItems.length} itens`}</span>
          <span class="chevron" class:open={expanded} aria-hidden="true">
            <Icon name="chevron-down" size={14} />
          </span>
        </button>
      </div>

      {#if expanded}
        <ul class="burst-list" id={panelId}>
          {#each burstItems as child (child.id)}
            <li class="burst-child">
              {#if child.href}
                <a class="burst-link" href={child.href}>
                  <span class="burst-child-title">{child.label}</span>
                  <span class="burst-child-meta">
                    {#if child.duration}
                      <span class="mono">{child.duration}</span>
                      <span aria-hidden="true">·</span>
                    {/if}
                    <time datetime={child.createdAt}>{child.time}</time>
                  </span>
                </a>
              {:else}
                <div class="burst-link static">
                  <span class="burst-child-title">{child.label}</span>
                  <span class="burst-child-meta">
                    {#if child.duration}
                      <span class="mono">{child.duration}</span>
                      <span aria-hidden="true">·</span>
                    {/if}
                    <time datetime={child.createdAt}>{child.time}</time>
                  </span>
                </div>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    {:else if href}
      <a class="embed-card" {href} aria-label={`${hrefLabel}: ${target}`}>
        <span class="embed-icon {sourceKind}" class:delivery={isDelivery} aria-hidden="true">
          <Icon name={embedIcon} size={17} />
        </span>
        <span class="embed-body">
          <span class="embed-title">{target}</span>
          <span class="embed-meta">
            <Chip tone={sourceTone}>{source}</Chip>
            {#if showProjectMeta}
              <span class="embed-project">{boardTitle}</span>
            {/if}
            {#if duration}
              <span class="embed-duration">{duration}</span>
            {/if}
          </span>
        </span>
        <span class="embed-arrow" aria-hidden="true">
          <Icon name="chevron-right" size={16} />
        </span>
      </a>
    {:else}
      <div class="embed-card static">
        <span class="embed-icon {sourceKind}" class:delivery={isDelivery} aria-hidden="true">
          <Icon name={embedIcon} size={17} />
        </span>
        <span class="embed-body">
          <span class="embed-title">{target}</span>
          <span class="embed-meta">
            <Chip tone={sourceTone}>{source}</Chip>
            {#if showProjectMeta}
              <span class="embed-project">{boardTitle}</span>
            {/if}
            {#if duration}
              <span class="embed-duration">{duration}</span>
            {/if}
          </span>
        </span>
      </div>
    {/if}
  </div>
</article>

<style>
  .activity-item {
    display: flex;
    gap: 0.75rem;
    align-items: flex-start;
    padding: 0.95rem 1rem;
    border-bottom: 1px solid var(--divider-hairline);
    color: var(--text-body);
    transition: background-color 0.14s ease;
  }

  .activity-item:hover {
    background: color-mix(in srgb, var(--surface-hover) 45%, transparent);
  }

  .avatar-col {
    flex: 0 0 auto;
    padding-top: 0.1rem;
  }

  .avatar-link {
    display: inline-flex;
    border-radius: 50%;
    text-decoration: none;
  }

  .avatar-link:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .content {
    min-width: 0;
    flex: 1 1 auto;
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.35rem;
  }

  .meta-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .author-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem 0.45rem;
    min-width: 0;
  }

  .author-link,
  .author-name {
    color: var(--text-strong);
    font: 700 var(--text-size-sm)/1.3 var(--app-font-display);
    text-decoration: none;
  }

  .author-link:hover {
    text-decoration: underline;
    text-underline-offset: 2px;
  }

  .author-link:focus-visible {
    outline: none;
    border-radius: var(--app-radius-sm);
    box-shadow: var(--focus-ring);
  }

  .author-row :global(.role-chip) {
    padding: 0.1rem 0.48rem;
    font-size: 0.68rem;
    font-weight: 600;
  }

  .dot {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .time {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
    white-space: nowrap;
  }

  .action-line {
    margin: 0;
    overflow-wrap: anywhere;
    color: var(--text-body);
    font-size: var(--text-size-body);
    line-height: var(--leading-body);
  }

  .inline-context strong {
    color: var(--text-strong);
    font-weight: 600;
  }

  /* Mini-embed contextual estilo Bluesky */
  .embed-card {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    margin-top: 0.25rem;
    padding: 0.7rem 0.85rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-card);
    color: inherit;
    text-decoration: none;
    transition:
      border-color 0.15s ease,
      background-color 0.15s ease;
  }

  a.embed-card:hover {
    border-color: var(--border-strong);
    background: var(--surface-card-raised);
  }

  a.embed-card:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .embed-icon {
    display: grid;
    place-items: center;
    width: 2rem;
    height: 2rem;
    border-radius: var(--app-radius-sm);
    flex: 0 0 auto;
    background: var(--surface-soft);
    color: var(--text-muted);
  }

  .embed-icon.ponto {
    background: var(--state-info-soft);
    color: var(--state-info);
  }

  .embed-icon.companion {
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .embed-icon.delivery {
    background: var(--state-success-soft);
    color: var(--state-success);
  }

  .embed-body {
    min-width: 0;
    flex: 1 1 auto;
    display: grid;
    gap: 0.3rem;
  }

  .embed-title {
    color: var(--text-strong);
    font: 600 var(--text-size-sm)/1.35 var(--app-font-display);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .embed-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem 0.55rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .embed-project {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .embed-duration {
    color: var(--text-strong);
    font-family: var(--app-font-mono);
    font-size: 0.72rem;
    font-weight: 500;
  }

  .embed-arrow {
    flex: 0 0 auto;
    color: var(--text-subtle);
    transition:
      transform 0.15s ease,
      color 0.15s ease;
  }

  a.embed-card:hover .embed-arrow {
    color: var(--brand-strong);
    transform: translateX(2px);
  }

  /* Controles e lista expansível de rajadas */
  .burst-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
    margin-top: 0.15rem;
  }

  .burst-toggle {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    border: 1px solid var(--border-subtle);
    border-radius: 999px;
    padding: 0.22rem 0.65rem;
    background: var(--surface-card);
    color: var(--social-accent);
    font: 600 var(--text-size-xs)/1.3 var(--app-font-body);
    cursor: pointer;
    transition:
      border-color 0.15s ease,
      background-color 0.15s ease;
  }

  .burst-toggle:hover {
    border-color: var(--border-strong);
    background: var(--surface-hover);
  }

  .burst-toggle:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .chevron {
    display: inline-flex;
    transition: transform 0.18s ease;
  }

  .chevron.open {
    transform: rotate(180deg);
  }

  .burst-list {
    list-style: none;
    margin: 0.35rem 0 0;
    padding: 0 0 0 0.85rem;
    border-left: 2px solid var(--divider-hairline);
    display: grid;
    gap: 0.2rem;
  }

  .burst-link {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.42rem 0.6rem;
    border-radius: var(--app-radius-sm);
    color: var(--text-body);
    text-decoration: none;
    font-size: var(--text-size-sm);
    transition: background-color 0.14s ease;
  }

  a.burst-link:hover {
    background: var(--surface-hover);
  }

  a.burst-link:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .burst-child-title {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    color: var(--text-strong);
    font-weight: 500;
  }

  .burst-child-meta {
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
    white-space: nowrap;
  }

  .mono {
    font-family: var(--app-font-mono);
  }

  @media (max-width: 640px) {
    .activity-item {
      padding: 0.85rem 0.75rem;
    }
  }
</style>
