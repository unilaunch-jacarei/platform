<script lang="ts" module>
  import { parseHoverCard, type HoverCardData } from "#lib/hover-card.ts";

  const CACHE_TTL_MS = 30_000;
  type CacheEntry = { data: HoverCardData; expiresAt: number };
  const cache = new Map<string, CacheEntry>();
  const pending = new Map<string, Promise<HoverCardData | null>>();

  async function loadHoverCard(id: string): Promise<HoverCardData | null> {
    const cached = cache.get(id);
    if (cached && cached.expiresAt > Date.now()) return cached.data;
    const inFlight = pending.get(id);
    if (inFlight) return inFlight;

    const request = fetch(`/api/hover-card/${encodeURIComponent(id)}`, {
      headers: { accept: "application/json" }
    })
      .then(async (response) => {
        if (!response.ok) return null;
        const payload = await response.json().catch(() => null);
        const parsed = parseHoverCard(payload);
        if (parsed) {
          cache.set(id, { data: parsed, expiresAt: Date.now() + CACHE_TTL_MS });
        }
        return parsed;
      })
      .catch(() => null)
      .finally(() => {
        pending.delete(id);
      });

    pending.set(id, request);
    return request;
  }

  function patchCachedFollow(id: string, following: boolean): void {
    const cached = cache.get(id);
    if (!cached) return;
    cached.data = {
      ...cached.data,
      vinculo: { ...cached.data.vinculo, seguindo: following }
    };
  }
</script>

<script lang="ts">
  import { onDestroy, onMount, tick, type Snippet } from "svelte";
  import { page } from "$app/state";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import { raridadeLabel, raridadeTone } from "#lib/badges.ts";
  import {
    cosmeticoCoverClass,
    cosmeticoEffectClass,
    cosmeticoFrameClass,
    cosmeticoTitleClass
  } from "#lib/cosmeticos.ts";
  import { formatNumber } from "#lib/formatters.ts";
  import {
    clampHoverCardPosition,
    HOVER_CLOSE_DELAY_MS,
    HOVER_OPEN_DELAY_MS,
    hoverCardHref
  } from "#lib/hover-card.ts";
  import { mapPerfilPresenceState } from "#lib/perfil.ts";
  import { papelContaLabel } from "#lib/papel-conta.ts";

  type ProfileHoverCardProps = {
    /** Participante alvo do Card de Perfil. */
    usuarioId: string;
    /** Nome exibido enquanto o payload leve carrega. */
    nome: string;
    /** Gatilho (normalmente um link para `/pessoas/[id]`). */
    children: Snippet;
    class?: string;
  };

  let {
    usuarioId,
    nome,
    children,
    class: className = ""
  }: ProfileHoverCardProps = $props();

  let triggerEl = $state<HTMLSpanElement | null>(null);
  let cardEl = $state<HTMLDivElement | null>(null);
  let open = $state(false);
  let ready = $state(false);
  let loading = $state(false);
  let loadError = $state(false);
  let hoverCapable = $state(true);
  let data = $state<HoverCardData | null>(null);
  let position = $state<{ top: number; left: number; placement: "top" | "bottom" }>({
    top: -9999,
    left: -9999,
    placement: "bottom"
  });
  let followingOverride = $state<boolean | null>(null);
  let followPending = $state(false);
  let followError = $state<string | null>(null);

  let activeTrigger: Element | null = null;
  let requestSeq = 0;
  let openTimer: ReturnType<typeof setTimeout> | null = null;
  let closeTimer: ReturnType<typeof setTimeout> | null = null;
  let suppressFocusOpen = false;

  let viewerId = $derived.by(() => {
    if (!page.data || typeof page.data !== "object") return null;
    const id = (page.data as Record<string, unknown>).userId;
    return typeof id === "string" ? id : null;
  });
  let isSelf = $derived(viewerId !== null && viewerId === usuarioId);

  let displayName = $derived(data?.nome.trim() || nome.trim() || "Participante");
  let presenceState = $derived(
    mapPerfilPresenceState(
      data?.presenca ?? { estado: "offline", atividade: null, projetoId: null, ativo: false }
    )
  );
  let presenceText = $derived(
    data?.presenca.ativo && data.presenca.atividade
      ? data.presenca.atividade
      : presenceState === "focused"
        ? "Focado"
        : presenceState === "online"
          ? "Online"
          : presenceState === "invisible"
            ? "Invisível"
            : "Offline"
  );

  let coverClass = $derived(cosmeticoCoverClass(data?.cosmeticosEquipados.capa?.tokenKey));
  let frameClass = $derived(cosmeticoFrameClass(data?.cosmeticosEquipados.moldura?.tokenKey));
  let effectClass = $derived(cosmeticoEffectClass(data?.cosmeticosEquipados.efeito?.tokenKey));
  let titleClass = $derived(cosmeticoTitleClass(data?.cosmeticosEquipados.titulo?.tokenKey));
  let following = $derived(followingOverride ?? data?.vinculo.seguindo ?? false);

  function isFocusVisible(element: Element): boolean {
    try {
      return element.matches(":focus-visible");
    } catch {
      return true;
    }
  }

  function clearOpenTimer(): void {
    if (openTimer !== null) {
      clearTimeout(openTimer);
      openTimer = null;
    }
  }

  function clearCloseTimer(): void {
    if (closeTimer !== null) {
      clearTimeout(closeTimer);
      closeTimer = null;
    }
  }

  function findTriggerElement(): Element | null {
    if (activeTrigger && activeTrigger.isConnected) return activeTrigger;
    if (!triggerEl) return null;
    return triggerEl.querySelector("a, button, [role='link']");
  }

  function updatePosition(): void {
    if (!cardEl) return;
    const trigger = findTriggerElement();
    if (!trigger) return;
    const triggerRect = trigger.getBoundingClientRect();
    const cardRect = cardEl.getBoundingClientRect();
    position = clampHoverCardPosition({
      trigger: {
        top: triggerRect.top,
        left: triggerRect.left,
        width: triggerRect.width,
        height: triggerRect.height
      },
      card: { width: cardRect.width || 344, height: cardRect.height || 280 },
      viewport: { width: window.innerWidth, height: window.innerHeight }
    });
  }

  async function showCard(triggerOverride?: Element | null): Promise<void> {
    if (!usuarioId) return;
    activeTrigger = triggerOverride ?? activeTrigger ?? findTriggerElement();
    clearCloseTimer();
    clearOpenTimer();
    open = true;
    ready = false;
    followError = null;
    if (data && data.id !== usuarioId) {
      data = null;
      followingOverride = null;
    }
    loading = !data;
    loadError = false;
    const seq = ++requestSeq;

    await tick();
    if (seq !== requestSeq || !open) return;
    updatePosition();
    ready = true;

    const result = await loadHoverCard(usuarioId);
    if (seq !== requestSeq) return;
    loading = false;
    if (result) {
      data = result;
      loadError = false;
      followingOverride = null;
    } else if (!data) {
      loadError = true;
    }

    await tick();
    if (seq === requestSeq && open) updatePosition();
  }

  function scheduleClose(delay: number = HOVER_CLOSE_DELAY_MS): void {
    clearOpenTimer();
    if (!open) return;
    clearCloseTimer();
    closeTimer = setTimeout(() => {
      closeTimer = null;
      closeCard();
    }, delay);
  }

  function closeCard(restoreFocus = false): void {
    clearOpenTimer();
    clearCloseTimer();
    if (restoreFocus && cardEl && document.activeElement instanceof Node && cardEl.contains(document.activeElement)) {
      const trigger = findTriggerElement();
      if (trigger instanceof HTMLElement) {
        suppressFocusOpen = true;
        trigger.focus();
      }
    }
    requestSeq += 1;
    open = false;
    ready = false;
    loading = false;
    followError = null;
  }

  function handleTriggerPointerEnter(event: PointerEvent): void {
    if (!usuarioId || !hoverCapable || event.pointerType === "touch") return;
    clearCloseTimer();
    if (open) return;
    activeTrigger = (event.target as Element | null)?.closest("a, button, [role='link']") ?? null;
    clearOpenTimer();
    openTimer = setTimeout(() => {
      openTimer = null;
      if (hoverCapable) void showCard(activeTrigger);
    }, HOVER_OPEN_DELAY_MS);
    // Antecipa o fetch durante o delay para o card abrir já preenchido.
    void loadHoverCard(usuarioId);
  }

  function handleTriggerPointerLeave(): void {
    clearOpenTimer();
    if (open) scheduleClose();
  }

  function handleTriggerFocusIn(event: FocusEvent): void {
    if (!usuarioId || !hoverCapable) return;
    if (suppressFocusOpen) {
      suppressFocusOpen = false;
      return;
    }
    const target = event.target as Element | null;
    if (!target || target === triggerEl || !isFocusVisible(target)) return;
    clearOpenTimer();
    clearCloseTimer();
    activeTrigger = target;
    void showCard(target);
  }

  function handleTriggerFocusOut(event: FocusEvent): void {
    const next = event.relatedTarget;
    if (next instanceof Node && (triggerEl?.contains(next) || cardEl?.contains(next))) return;
    scheduleClose();
  }

  function handleCardPointerEnter(): void {
    clearCloseTimer();
  }

  function handleCardPointerLeave(): void {
    scheduleClose();
  }

  function handleCardFocusIn(): void {
    clearCloseTimer();
  }

  function handleCardFocusOut(event: FocusEvent): void {
    const next = event.relatedTarget;
    if (next instanceof Node && (cardEl?.contains(next) || triggerEl?.contains(next))) return;
    scheduleClose();
  }

  function handleWindowKeydown(event: KeyboardEvent): void {
    if (event.key !== "Escape" || !open) return;
    event.preventDefault();
    closeCard(true);
  }

  async function toggleFollow(): Promise<void> {
    if (!data || followPending || isSelf) return;
    followPending = true;
    followError = null;
    const next = !following;
    try {
      const response = await fetch(`/api/seguir/${encodeURIComponent(usuarioId)}`, {
        method: next ? "POST" : "DELETE",
        headers: { "content-type": "application/json" }
      });
      if (!response.ok) {
        followError = "Não foi possível atualizar a Conexão agora.";
        return;
      }
      const body = (await response.json().catch(() => null)) as { seguindo?: boolean } | null;
      const actual = typeof body?.seguindo === "boolean" ? body.seguindo : next;
      followingOverride = actual;
      if (data) {
        data = { ...data, vinculo: { ...data.vinculo, seguindo: actual } };
      }
      patchCachedFollow(usuarioId, actual);
    } catch {
      followError = "Não foi possível atualizar a Conexão agora.";
    } finally {
      followPending = false;
    }
  }

  function portal(node: HTMLElement) {
    document.body.appendChild(node);
    return {
      destroy() {
        node.remove();
      }
    };
  }

  onMount(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(hover: hover) and (pointer: fine)");
    hoverCapable = query.matches;
    const onChange = (event: MediaQueryListEvent) => {
      hoverCapable = event.matches;
      if (!hoverCapable) closeCard();
    };
    query.addEventListener("change", onChange);
    return () => query.removeEventListener("change", onChange);
  });

  onDestroy(() => {
    clearOpenTimer();
    clearCloseTimer();
  });

  $effect(() => {
    if (!open) return;
    const reflow = () => updatePosition();
    window.addEventListener("resize", reflow);
    window.addEventListener("scroll", reflow, true);
    return () => {
      window.removeEventListener("resize", reflow);
      window.removeEventListener("scroll", reflow, true);
    };
  });
</script>

<span
  bind:this={triggerEl}
  role="presentation"
  class="profile-hover-trigger {className}"
  onpointerenter={handleTriggerPointerEnter}
  onpointerleave={handleTriggerPointerLeave}
  onfocusin={handleTriggerFocusIn}
  onfocusout={handleTriggerFocusOut}
>
  {@render children()}
</span>

{#if open}
  <div
    bind:this={cardEl}
    use:portal
    class="hover-card {effectClass}"
    class:plain={!effectClass}
    class:ready={ready}
    class:placement-top={position.placement === "top"}
    style:top={`${position.top}px`}
    style:left={`${position.left}px`}
    role="dialog"
    aria-label={`Card de Perfil de ${displayName}`}
    tabindex="-1"
    onpointerenter={handleCardPointerEnter}
    onpointerleave={handleCardPointerLeave}
    onfocusin={handleCardFocusIn}
    onfocusout={handleCardFocusOut}
  >
    <div class="hover-card-panel">
      <div class="hover-cover {coverClass}" class:cover-default={!coverClass}></div>

      <div class="hover-body">
        <div class="hover-avatar-row">
          <div class="hover-avatar {frameClass}" class:avatar-default={!frameClass}>
            <Avatar name={displayName} size="lg" presence={presenceState} decorative />
          </div>

          {#if data && !isSelf}
            <button
              type="button"
              class="follow-btn"
              class:active={following}
              disabled={followPending}
              aria-pressed={following}
              aria-label={`${following ? "Seguindo" : "Seguir"} ${displayName}`}
              onclick={toggleFollow}
            >
              {followPending ? "Atualizando…" : following ? "Seguindo" : "Seguir"}
            </button>
          {/if}
        </div>

        <div class="hover-names">
          <div class="hover-name-row">
            <strong class="hover-name">{displayName}</strong>
            {#if data}
              <Chip tone="brand">{papelContaLabel(data.papelConta)}</Chip>
            {/if}
            {#if data && titleClass}
              <span class={titleClass}>{data.cosmeticosEquipados.titulo?.nome}</span>
            {/if}
          </div>

          {#if data}
            <div class="hover-presence">
              <PresenceDot state={presenceState} label={presenceText} />
              {#if data.presenca.ativo && data.presenca.atividade}
                <span class="hover-activity">{data.presenca.atividade}</span>
              {/if}
            </div>
            {#if data.vinculo.colegas || data.vinculo.meSegue}
              <div class="hover-link-chips">
                {#if data.vinculo.colegas}
                  <Chip tone="social">Colega de Projeto</Chip>
                {/if}
                {#if data.vinculo.meSegue}
                  <Chip tone="neutral">Segue você</Chip>
                {/if}
              </div>
            {/if}
          {:else if loading}
            <p class="hover-hint">Carregando Card de Perfil…</p>
          {:else if loadError}
            <p class="hover-hint" role="status">Não foi possível carregar os detalhes agora.</p>
          {/if}
        </div>
      </div>

      {#if data}
        <dl class="hover-stats">
          <div>
            <dt>Seguindo</dt>
            <dd class="tabular-nums">{formatNumber(data.contadores.seguindo)}</dd>
          </div>
          <div>
            <dt>Seguidores</dt>
            <dd class="tabular-nums">{formatNumber(data.contadores.seguidores)}</dd>
          </div>
          <div>
            <dt>Badges</dt>
            <dd class="tabular-nums">{formatNumber(data.totalBadges)}</dd>
          </div>
        </dl>

        <section class="hover-badges" aria-label="Badges em destaque">
          <span class="hover-section-label">Badges em destaque</span>
          {#if data.badgesDestaque.length === 0}
            <p class="hover-hint">Nenhuma Badge fixada ainda.</p>
          {:else}
            <ul class="hover-badge-list">
              {#each data.badgesDestaque as badge (badge.id)}
                <li class="hover-badge">
                  <span class="hover-badge-icon" aria-hidden="true">
                    {#if badge.imageUrl}
                      <img src={badge.imageUrl} alt="" />
                    {:else}
                      <Icon name="award" size={14} />
                    {/if}
                  </span>
                  <span class="hover-badge-name">{badge.name}</span>
                  <Chip tone={raridadeTone(badge.raridade)}>{raridadeLabel(badge.raridade)}</Chip>
                </li>
              {/each}
            </ul>
          {/if}
        </section>

        {#if followError}
          <p class="hover-error" role="alert">{followError}</p>
        {/if}
      {/if}

      <div class="hover-actions">
        <a class="hover-profile-link" href={hoverCardHref(data?.id ?? usuarioId)}>
          Ver perfil
          <Icon name="arrow-right" size={13} />
        </a>
      </div>
    </div>
  </div>
{/if}

<svelte:window onkeydown={handleWindowKeydown} />

<style>
  .profile-hover-trigger {
    display: contents;
  }

  .hover-card {
    position: fixed;
    z-index: 80;
    width: min(21.5rem, calc(100vw - 1.5rem));
    max-width: calc(100vw - 1.5rem);
    border-radius: var(--app-radius-md);
    visibility: hidden;
  }

  .hover-card.ready {
    visibility: visible;
  }

  .hover-card.plain {
    border: 1px solid var(--border-strong);
    background: var(--surface-card);
    box-shadow: var(--shadow-popover);
  }

  .hover-card-panel {
    border-radius: inherit;
    background: var(--surface-card);
    overflow: hidden;
    color: var(--text-body);
  }

  .hover-cover {
    height: 5rem;
    background-size: cover;
    background-position: center;
  }

  .hover-cover.cover-default {
    background-image: var(--profile-cover-glow), var(--profile-cover-bg);
  }

  .hover-body {
    display: flex;
    align-items: flex-end;
    gap: 0.75rem;
    padding: 0 0.95rem;
    margin-top: -1.75rem;
  }

  .hover-avatar-row {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.6rem;
    flex: 1 1 auto;
    min-width: 0;
  }

  .hover-avatar {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 999px;
    flex: 0 0 auto;
  }

  .hover-avatar.avatar-default {
    padding: 2px;
    background: var(--surface-card);
    box-shadow: var(--shadow-card);
  }

  .hover-names {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    padding: 0.65rem 0.95rem 0.75rem;
    min-width: 0;
  }

  .hover-name-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    min-width: 0;
  }

  .hover-name {
    color: var(--text-strong);
    font: 700 1rem/1.25 var(--app-font-display);
    overflow-wrap: anywhere;
  }

  .hover-presence {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }

  .hover-activity {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .hover-link-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .hover-hint {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.4;
  }

  .hover-stats {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.4rem;
    margin: 0;
    padding: 0 0.95rem 0.75rem;
  }

  .hover-stats > div {
    display: flex;
    flex-direction: column;
    gap: 0.1rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: var(--surface-soft);
    padding: 0.45rem 0.55rem;
  }

  .hover-stats dt {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .hover-stats dd {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-sm) var(--app-font-display);
  }

  .hover-badges {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    padding: 0 0.95rem 0.75rem;
  }

  .hover-section-label {
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
    letter-spacing: 0.02em;
    text-transform: uppercase;
  }

  .hover-badge-list {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .hover-badge {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    min-width: 0;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: var(--surface-soft);
    padding: 0.35rem 0.5rem;
  }

  .hover-badge-icon {
    display: inline-grid;
    place-items: center;
    width: 1.5rem;
    height: 1.5rem;
    border-radius: var(--app-radius-sm);
    background: var(--brand-soft);
    color: var(--brand-strong);
    overflow: hidden;
    flex: 0 0 auto;
  }

  .hover-badge-icon img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .hover-badge-name {
    flex: 1 1 auto;
    min-width: 0;
    color: var(--text-strong);
    font: 600 var(--text-size-xs) var(--app-font-body);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .hover-error {
    margin: 0 0.95rem 0.75rem;
    border: 1px solid var(--alert-danger-border);
    border-radius: var(--app-radius-sm);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
    padding: 0.4rem 0.55rem;
    font-size: var(--text-size-xs);
  }

  .hover-actions {
    display: flex;
    justify-content: flex-end;
    border-top: 1px solid var(--divider-hairline);
    padding: 0.6rem 0.95rem;
  }

  .hover-profile-link {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    color: var(--brand-strong);
    font: 600 var(--text-size-xs) var(--app-font-body);
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .hover-profile-link:hover {
    text-decoration: underline;
  }

  .hover-profile-link:focus-visible,
  .follow-btn:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  .follow-btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 2rem;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    background: var(--surface-card);
    color: var(--text-body);
    padding: 0.25rem 0.8rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    white-space: nowrap;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease;
  }

  .follow-btn:hover:not(:disabled) {
    background: var(--surface-hover);
    border-color: var(--social-accent);
    color: var(--text-strong);
  }

  .follow-btn.active {
    border-color: var(--brand);
    background: var(--brand);
    color: var(--brand-fg);
  }

  .follow-btn.active:hover:not(:disabled) {
    border-color: var(--brand-strong);
    background: var(--brand-strong);
    color: var(--brand-fg);
  }

  .follow-btn:disabled {
    opacity: 0.7;
    cursor: progress;
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  @media (prefers-reduced-motion: reduce) {
    .follow-btn {
      transition: none;
    }
  }
</style>
