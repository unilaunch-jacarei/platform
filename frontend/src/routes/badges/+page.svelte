<script lang="ts">
  import { enhance } from '$app/forms';
  import type { PageData } from './$types';
  import Icon from '#lib/components/atoms/Icon/Icon.svelte';
  import Avatar from '#lib/components/social/Avatar/Avatar.svelte';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import ProfileHoverCard from '#lib/components/social/ProfileHoverCard/ProfileHoverCard.svelte';
  import { formatDate, formatNumber } from '#lib/formatters.ts';
  import { papelContaLabel } from '#lib/papel-conta.ts';
  import {
    BADGE_ABAS,
    badgeCriteriaLabel,
    countPinnedBadges,
    formatCreditReward,
    MAX_PINNED_BADGES,
    raridadeLabel,
    raridadeTone,
    type BadgeAba
  } from '#lib/badges.ts';

  let { data, form }: { data: PageData; form: { message?: string; error?: string } | null } =
    $props();

  let conqueredIds = $derived(new Set(data.minhas.map((item) => item.badgeId)));
  let pinnedCount = $derived(countPinnedBadges(data.minhas));

  function abaHref(key: BadgeAba): string {
    return key === 'catalogo' ? '/badges' : `/badges?aba=${key}`;
  }

  function badgeIconName(grantType: 'automatic' | 'merit'): 'clock' | 'award' {
    return grantType === 'automatic' ? 'clock' : 'award';
  }
</script>

<svelte:head>
  <title>Badges | UniLaunch</title>
  <meta
    name="description"
    content="Catálogo de Badges, suas conquistas fixadas em destaque e reconhecimentos recentes da comunidade."
  />
</svelte:head>

<section class="badges-page" aria-labelledby="badges-heading">
  <header class="badges-hero">
    <div class="hero-copy">
      <div class="hero-title-row">
        <span class="hero-icon" aria-hidden="true">
          <Icon name="award" size={20} />
        </span>
        <h1 id="badges-heading">Badges</h1>
      </div>
      <p>
        Conquiste reconhecimentos por horas no Ponto ou mérito na comunidade e acumule Créditos
        para personalizar seu perfil na Loja.
      </p>
    </div>

    <div class="saldo-card">
      <div class="saldo-meta">
        <span class="saldo-label">Seu saldo</span>
        <strong class="saldo-value tabular-nums">{formatNumber(data.saldo)} Créditos</strong>
      </div>
      <a href="/loja" class="saldo-link">
        <span>Ir para a Loja</span>
        <Icon name="arrow-right" size={14} />
      </a>
    </div>
  </header>

  <nav class="tabs-bar" aria-label="Seções de Badges">
    {#each BADGE_ABAS as tab (tab.key)}
      <a
        href={abaHref(tab.key)}
        class="tab-link"
        class:active={data.aba === tab.key}
        aria-current={data.aba === tab.key ? 'page' : undefined}
      >
        <span>{tab.label}</span>
        {#if tab.key === 'minhas'}
          <span class="tab-count tabular-nums">{data.minhas.length}</span>
        {/if}
      </a>
    {/each}
  </nav>

  {#if form?.error}
    <div class="feedback error" role="alert">
      <Icon name="info" size={16} />
      <span>{form.error}</span>
    </div>
  {:else if form?.message}
    <div class="feedback success" role="status">
      <Icon name="check" size={16} />
      <span>{form.message}</span>
    </div>
  {/if}

  {#if data.unavailable}
    <div class="empty-state">
      <h2>Não foi possível carregar as Badges</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </div>
  {:else if data.aba === 'catalogo'}
    {#if data.catalogo.length === 0}
      <div class="empty-state">
        <h2>Catálogo vazio</h2>
        <p>Novas Badges serão publicadas aqui em breve pela moderação.</p>
      </div>
    {:else}
      <div class="badges-grid">
        {#each data.catalogo as badge (badge.id)}
          {@const conquered = conqueredIds.has(badge.id)}
          <article class="badge-card" class:conquered>
            <div class="card-top">
              <div class="badge-art" aria-hidden="true">
                <Icon name={badgeIconName(badge.grantType)} size={22} />
              </div>
              <div class="card-chips">
                <Chip tone={raridadeTone(badge.raridade)}>{raridadeLabel(badge.raridade)}</Chip>
                {#if conquered}
                  <Chip tone="success">
                    <Icon name="check" size={12} />
                    <span>Conquistada</span>
                  </Chip>
                {/if}
              </div>
            </div>

            <div class="card-body">
              <h2>{badge.name}</h2>
              {#if badge.description}
                <p class="card-desc">{badge.description}</p>
              {/if}
            </div>

            <footer class="card-footer">
              <span class="criteria-label">
                <Icon name={badgeIconName(badge.grantType)} size={13} />
                <span>{badgeCriteriaLabel(badge)}</span>
              </span>
              <span class="reward-pill tabular-nums">
                <Icon name="sparkles" size={13} />
                <span>{formatCreditReward(badge.creditReward)}</span>
              </span>
            </footer>
          </article>
        {/each}
      </div>
    {/if}
  {:else if data.aba === 'minhas'}
    <div class="minhas-header">
      <div class="pin-counter">
        <Icon name="sparkles" size={15} />
        <span class="tabular-nums">{pinnedCount}/{MAX_PINNED_BADGES} fixadas</span>
        <span class="pin-hint">Fixe até {MAX_PINNED_BADGES} Badges para destacar no seu Card de Perfil.</span>
      </div>
    </div>

    {#if data.minhas.length === 0}
      <div class="empty-state">
        <h2>Você ainda não conquistou Badges</h2>
        <p>Explore o catálogo para descobrir os próximos marcos e ganhar Créditos.</p>
        <a href="/badges" class="cta-link">Ver catálogo</a>
      </div>
    {:else}
      <div class="badges-grid">
        {#each data.minhas as item (item.id)}
          {#if item.badge}
            <article class="badge-card conquered" class:pinned={item.isPinned}>
              <div class="card-top">
                <div class="badge-art" aria-hidden="true">
                  <Icon name={badgeIconName(item.badge.grantType)} size={22} />
                </div>
                <div class="card-chips">
                  <Chip tone={raridadeTone(item.badge.raridade)}>
                    {raridadeLabel(item.badge.raridade)}
                  </Chip>
                  {#if item.isPinned}
                    <Chip tone="brand">Fixada</Chip>
                  {/if}
                </div>
              </div>

              <div class="card-body">
                <h2>{item.badge.name}</h2>
                {#if item.justification}
                  <p class="card-desc">"{item.justification}"</p>
                {:else if item.badge.description}
                  <p class="card-desc">{item.badge.description}</p>
                {/if}
                <p class="award-date tabular-nums">Conquistada em {formatDate(item.awardedAt)}</p>
              </div>

              <footer class="card-footer">
                <span class="reward-pill tabular-nums">
                  <Icon name="sparkles" size={13} />
                  <span>{formatCreditReward(item.badge.creditReward)}</span>
                </span>

                <form method="POST" action="?/pin" use:enhance>
                  <input type="hidden" name="user_badge_id" value={item.id} />
                  <input type="hidden" name="is_pinned" value={item.isPinned ? 'false' : 'true'} />
                  <button
                    type="submit"
                    class="pin-btn"
                    class:is-pinned={item.isPinned}
                    disabled={!item.isPinned && pinnedCount >= MAX_PINNED_BADGES}
                  >
                    {#if item.isPinned}
                      <Icon name="check" size={13} />
                      <span>Fixada</span>
                    {:else}
                      <span>Fixar em destaque</span>
                    {/if}
                  </button>
                </form>
              </footer>
            </article>
          {/if}
        {/each}
      </div>
    {/if}
  {:else}
    {#if data.comunidade.length === 0}
      <div class="empty-state">
        <h2>Nenhuma conquista recente</h2>
        <p>Quando participantes conquistarem Badges, os reconhecimentos aparecerão aqui.</p>
      </div>
    {:else}
      <ul class="community-list">
        {#each data.comunidade as award (award.id)}
          <li class="community-item">
            <ProfileHoverCard usuarioId={award.user.id} nome={award.user.nome}>
              <a href={`/pessoas/${award.user.id}`} class="community-user">
                <Avatar name={award.user.nome} size="md" decorative />
                <div class="community-user-info">
                  <strong>{award.user.nome}</strong>
                  <span>{papelContaLabel(award.user.papelConta)}</span>
                </div>
              </a>
            </ProfileHoverCard>

            <div class="community-badge">
              <span class="community-badge-name">{award.badge.name}</span>
              <div class="community-chips">
                <Chip tone={raridadeTone(award.badge.raridade)}>
                  {raridadeLabel(award.badge.raridade)}
                </Chip>
                <span class="reward-pill tabular-nums">
                  {formatCreditReward(award.badge.creditReward)}
                </span>
              </div>
            </div>

            <time class="community-date tabular-nums" datetime={award.awardedAt}>
              {formatDate(award.awardedAt)}
            </time>
          </li>
        {/each}
      </ul>
    {/if}
  {/if}
</section>

<style>
  .badges-page {
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
    max-width: 68rem;
    margin: 0 auto;
    padding: 1.5rem 1rem 3rem;
  }

  .badges-hero {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 1.25rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1.5rem;
  }

  .hero-copy {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    max-width: 38rem;
  }

  .hero-title-row {
    display: flex;
    align-items: center;
    gap: 0.65rem;
  }

  .hero-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.25rem;
    height: 2.25rem;
    border-radius: var(--app-radius-md);
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .badges-hero h1 {
    margin: 0;
    color: var(--text-strong);
    font: 700 1.45rem/1.2 var(--app-font-display);
  }

  .badges-hero p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  .saldo-card {
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    min-width: 13rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    padding: 0.9rem 1.05rem;
  }

  .saldo-meta {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
  }

  .saldo-label {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .saldo-value {
    color: var(--text-strong);
    font: 700 1.15rem/1.2 var(--app-font-display);
  }

  .saldo-link {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: var(--brand-strong);
    font: 600 var(--text-size-xs) var(--app-font-body);
    text-decoration: none;
  }

  .saldo-link:hover {
    text-decoration: underline;
  }

  .tabs-bar {
    position: sticky;
    top: var(--mobile-header-height, 0px);
    z-index: 10;
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    border-bottom: 1px solid var(--border-subtle);
    background: var(--surface-canvas);
    padding: 0.45rem 0;
  }

  .tab-link {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    border-radius: var(--app-radius-md);
    padding: 0.5rem 0.9rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm) var(--app-font-body);
    text-decoration: none;
    transition: background-color 140ms ease, color 140ms ease;
  }

  .tab-link:hover {
    background: var(--surface-soft);
    color: var(--text-strong);
  }

  .tab-link.active {
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .tab-count {
    border-radius: 999px;
    background: var(--surface-card);
    padding: 0.05rem 0.45rem;
    font-size: var(--text-size-xs);
    color: var(--text-muted);
  }

  .feedback {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.7rem 0.95rem;
    font-size: var(--text-size-sm);
  }

  .feedback.error {
    background: var(--state-danger-soft);
    color: var(--state-danger);
    border-color: color-mix(in srgb, var(--state-danger) 30%, transparent);
  }

  .feedback.success {
    background: var(--state-success-soft);
    color: var(--state-success);
    border-color: color-mix(in srgb, var(--state-success) 30%, transparent);
  }

  .minhas-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
  }

  .pin-counter {
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    color: var(--text-strong);
    font: 600 var(--text-size-sm) var(--app-font-body);
  }

  .pin-hint {
    color: var(--text-muted);
    font-weight: 400;
    font-size: var(--text-size-xs);
  }

  .badges-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(17.5rem, 1fr));
    gap: 1rem;
  }

  .badge-card {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 1rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1.15rem;
  }

  .badge-card.conquered {
    border-color: color-mix(in srgb, var(--state-success) 35%, var(--border-subtle));
  }

  .badge-card.pinned {
    border-color: color-mix(in srgb, var(--brand) 55%, var(--border-subtle));
  }

  .card-top {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .badge-art {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.75rem;
    height: 2.75rem;
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    color: var(--brand-strong);
  }

  .card-chips {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 0.35rem;
  }

  .card-body {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
  }

  .card-body h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 1rem/1.3 var(--app-font-display);
  }

  .card-desc {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.45;
  }

  .award-date {
    margin: 0.25rem 0 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .card-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.65rem;
    border-top: 1px solid var(--border-subtle);
    padding-top: 0.85rem;
  }

  .criteria-label {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .reward-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    color: var(--brand-strong);
    font: 600 var(--text-size-xs) var(--app-font-body);
  }

  .pin-btn {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    color: var(--text-strong);
    padding: 0.38rem 0.7rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    cursor: pointer;
  }

  .pin-btn.is-pinned {
    border-color: color-mix(in srgb, var(--brand) 45%, transparent);
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .pin-btn:disabled {
    opacity: 0.55;
    cursor: not-allowed;
  }

  .community-list {
    display: flex;
    flex-direction: column;
    gap: 0.65rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .community-item {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 0.95rem 1.15rem;
  }

  .community-user {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    color: inherit;
    text-decoration: none;
  }

  .community-user:hover strong {
    color: var(--brand-strong);
    text-decoration: underline;
  }

  .community-user-info {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
  }

  .community-user-info strong {
    color: var(--text-strong);
    font-size: var(--text-size-sm);
  }

  .community-user-info span {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .community-badge {
    display: flex;
    flex-direction: column;
    gap: 0.3rem;
    flex: 1 1 12rem;
  }

  .community-badge-name {
    color: var(--text-strong);
    font: 600 var(--text-size-sm) var(--app-font-body);
  }

  .community-chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  .community-date {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.45rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 2.5rem 1.5rem;
    text-align: center;
  }

  .empty-state h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 1.05rem/1.3 var(--app-font-display);
  }

  .empty-state p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  .cta-link {
    margin-top: 0.5rem;
    color: var(--brand-strong);
    font: 600 var(--text-size-sm) var(--app-font-body);
    text-decoration: none;
  }

  .cta-link:hover {
    text-decoration: underline;
  }
</style>
