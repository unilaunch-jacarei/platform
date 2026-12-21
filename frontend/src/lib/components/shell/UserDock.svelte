<script lang="ts">
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";
  import {
    derivePresence,
    PRESENCA_OPTIONS,
    presencaLabel,
    type PresencaPreference
  } from "#lib/presenca.ts";
  import { choosePresenca, useLocalPresenca } from "#lib/presenca-client.svelte.ts";
  import { formatNumber } from "#lib/formatters.ts";
  import { buildPresencaHeartbeat } from "#lib/shell.ts";

  type UserDockProps = {
    user: { nome: string; email: string; papelConta: PapelConta; isSuperuser: boolean };
    activePonto: { boardId: string; boardTitle: string | null } | null;
    pathname: string;
    creditosSaldo: number | null;
  };

  let { user, activePonto, pathname, creditosSaldo }: UserDockProps = $props();

  let open = $state(false);
  let dockEl = $state<HTMLDivElement | null>(null);
  let triggerEl = $state<HTMLButtonElement | null>(null);

  let preferencia = useLocalPresenca();
  let displayName = $derived(user.nome.trim() || user.email);
  let derivedPresence = $derived(
    derivePresence({ preference: preferencia, activePonto, pathname })
  );
  let stateLabel = $derived(presencaLabel(preferencia));
  let activityText = $derived(
    derivedPresence.visible && derivedPresence.activity ? derivedPresence.activity : stateLabel
  );
  let creditosLabel = $derived(
    creditosSaldo === null ? "—" : formatNumber(creditosSaldo)
  );
  let creditosAria = $derived(
    creditosSaldo === null
      ? "Saldo de Créditos indisponível no momento. Abrir Loja"
      : `${creditosLabel} Créditos. Abrir Loja`
  );
  let onLoja = $derived(pathname === "/loja" || pathname.startsWith("/loja/"));

  function closePopover(restoreFocus = false) {
    open = false;
    if (restoreFocus) {
      triggerEl?.focus();
    }
  }

  function togglePopover() {
    open = !open;
  }

  async function selectPresenca(next: PresencaPreference) {
    const saved = choosePresenca(next);
    try {
      await fetch("/api/presenca", {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ estado: saved })
      });
    } catch {
      // Mantém preferência local mesmo em caso de falha de rede.
    }

    if (typeof document === "undefined" || document.visibilityState === "visible") {
      try {
        await fetch("/api/presenca/ping", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(buildPresencaHeartbeat({ pathname, activePonto }))
        });
      } catch {
        // Heartbeat é best-effort.
      }
    }
  }

  $effect(() => {
    if (!open) return;

    const handleKeydown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closePopover(true);
      }
    };

    const handlePointerDown = (event: PointerEvent) => {
      if (!dockEl) return;
      if (event.target instanceof Node && !dockEl.contains(event.target)) {
        closePopover(false);
      }
    };

    window.addEventListener("keydown", handleKeydown);
    window.addEventListener("pointerdown", handlePointerDown);
    return () => {
      window.removeEventListener("keydown", handleKeydown);
      window.removeEventListener("pointerdown", handlePointerDown);
    };
  });
</script>

<div class="user-dock" bind:this={dockEl}>
  {#if open}
    <div
      class="dock-popover"
      id="user-dock-popover"
      role="dialog"
      aria-label="Status e conta"
    >
      <header class="popover-header">
        <Avatar name={displayName} size="md" presence={derivedPresence.state} decorative />
        <div class="popover-identity">
          <strong>{displayName}</strong>
          <span>{papelContaLabel(user.papelConta)}</span>
        </div>
      </header>

      <fieldset class="presence-fieldset">
        <legend>Sua Presença</legend>
        {#each PRESENCA_OPTIONS as option (option.value)}
          <label class="presence-option" class:selected={preferencia === option.value}>
            <input
              type="radio"
              name="dock-presenca"
              value={option.value}
              checked={preferencia === option.value}
              onchange={() => selectPresenca(option.value)}
            />
            <span class="dot {option.value}" aria-hidden="true"></span>
            <span class="option-copy">
              <strong>{option.label}</strong>
              <small>{option.hint}</small>
            </span>
          </label>
        {/each}
      </fieldset>

      <div class="popover-divider" role="separator"></div>

      <div class="popover-actions">
        <div class="theme-row">
          <span class="row-label">Aparência</span>
          <ThemeToggle variant="pill" />
        </div>

        <a class="popover-link" href="/perfil" onclick={() => closePopover(false)}>
          <Icon name="user" size={16} />
          <span>Currículo Vivo</span>
        </a>

        <a class="popover-link" href="/loja" onclick={() => closePopover(false)}>
          <Icon name="store" size={16} />
          <span>Loja de Cosméticos</span>
        </a>

        <form method="POST" action="/logout">
          <button type="submit" class="popover-logout">
            <Icon name="logout" size={16} />
            <span>Sair</span>
          </button>
        </form>
      </div>
    </div>
  {/if}

  <a
    class="dock-credits"
    class:active={onLoja}
    href="/loja"
    title="Ver saldo e Loja de Cosméticos"
    aria-label={creditosAria}
  >
    <span class="dock-credits-icon" aria-hidden="true">
      <Icon name="coins" size={15} />
    </span>
    <span class="dock-credits-label">Créditos</span>
    <strong class="dock-credits-value tabular-nums">{creditosLabel}</strong>
    <span class="dock-credits-arrow" aria-hidden="true">
      <Icon name="chevron-right" size={13} />
    </span>
  </a>

  <button
    type="button"
    class="dock-trigger"
    class:active={open}
    bind:this={triggerEl}
    aria-expanded={open}
    aria-controls="user-dock-popover"
    aria-haspopup="dialog"
    onclick={togglePopover}
  >
    <Avatar name={displayName} size="sm" presence={derivedPresence.state} decorative />
    <span class="dock-copy">
      <strong class="dock-name">{displayName}</strong>
      <span class="dock-status" title={activityText}>{activityText}</span>
    </span>
    <span class="dock-chevron" class:open aria-hidden="true">
      <Icon name="chevron-down" size={15} />
    </span>
  </button>
</div>

<style>
  .user-dock {
    position: relative;
    margin-top: auto;
    padding: 0.5rem;
    border-top: 1px solid var(--dock-border);
    background: var(--dock-bg);
  }

  .dock-credits {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    min-height: 2.25rem;
    margin-bottom: 0.35rem;
    padding: 0.35rem 0.55rem;
    box-sizing: border-box;
    border: 1px solid var(--dock-border);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--dock-fg);
    text-decoration: none;
    transition: background-color 140ms ease, border-color 140ms ease;
  }

  .dock-credits:hover,
  .dock-credits.active {
    background: var(--dock-hover);
    border-color: var(--border-strong);
  }

  .dock-credits:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .dock-credits-icon,
  .dock-credits-arrow {
    display: inline-flex;
    flex: 0 0 auto;
    color: var(--dock-fg-muted);
  }

  .dock-credits-label {
    flex: 1 1 auto;
    min-width: 0;
    color: var(--dock-fg-muted);
    font: 600 0.72rem/1.25 var(--app-font-body);
    white-space: nowrap;
  }

  .dock-credits-value {
    color: var(--dock-fg);
    font: 700 0.8rem/1.25 var(--app-font-display);
    white-space: nowrap;
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  .dock-trigger {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    width: 100%;
    min-height: 3rem;
    padding: 0.35rem 0.45rem;
    border: 0;
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--dock-fg);
    text-align: left;
    cursor: pointer;
    transition: background-color 140ms ease;
  }

  .dock-trigger:hover,
  .dock-trigger.active {
    background: var(--dock-hover);
  }

  .dock-trigger:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .dock-copy {
    display: grid;
    min-width: 0;
    flex: 1 1 auto;
    gap: 0.08rem;
  }

  .dock-name {
    overflow: hidden;
    color: var(--dock-fg);
    font: 600 0.84rem/1.25 var(--app-font-display);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .dock-status {
    overflow: hidden;
    color: var(--dock-fg-muted);
    font: 400 0.72rem/1.25 var(--app-font-body);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .dock-chevron {
    display: inline-flex;
    color: var(--dock-fg-muted);
    transform: rotate(180deg);
    transition: transform 150ms ease;
  }

  .dock-chevron.open {
    transform: rotate(0deg);
  }

  .dock-popover {
    position: absolute;
    z-index: 40;
    right: 0.5rem;
    bottom: calc(100% + 0.45rem);
    left: 0.5rem;
    display: grid;
    gap: 0.75rem;
    padding: 0.85rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--app-radius-md);
    background: var(--surface-card-raised);
    box-shadow: var(--shadow-popover);
    color: var(--text-body);
  }

  .popover-header {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    min-width: 0;
  }

  .popover-identity {
    display: grid;
    min-width: 0;
    gap: 0.1rem;
  }

  .popover-identity strong {
    overflow: hidden;
    color: var(--text-strong);
    font: 700 0.88rem/1.25 var(--app-font-display);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .popover-identity span {
    color: var(--text-muted);
    font-size: 0.74rem;
  }

  .presence-fieldset {
    display: grid;
    gap: 0.3rem;
    margin: 0;
    padding: 0;
    border: 0;
  }

  .presence-fieldset legend {
    margin-bottom: 0.35rem;
    color: var(--text-muted);
    font: 600 0.74rem var(--app-font-display);
  }

  .presence-option {
    position: relative;
    display: flex;
    align-items: flex-start;
    gap: 0.55rem;
    padding: 0.45rem 0.55rem;
    border-radius: var(--app-radius-sm);
    cursor: pointer;
    transition: background-color 120ms ease;
  }

  .presence-option:hover {
    background: var(--surface-hover);
  }

  .presence-option.selected {
    background: var(--brand-soft);
  }

  .presence-option:focus-within {
    box-shadow: var(--focus-ring);
  }

  .presence-option input {
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }

  .dot {
    width: 0.58rem;
    height: 0.58rem;
    margin-top: 0.25rem;
    flex: 0 0 auto;
    border-radius: 50%;
  }

  .dot.online {
    background: var(--presence-online);
  }

  .dot.focado {
    background: var(--presence-focused);
  }

  .dot.invisivel {
    background: var(--presence-invisible);
  }

  .option-copy {
    display: grid;
    gap: 0.08rem;
    min-width: 0;
  }

  .option-copy strong {
    color: var(--text-strong);
    font: 600 0.8rem/1.25 var(--app-font-body);
  }

  .option-copy small {
    color: var(--text-muted);
    font-size: 0.7rem;
    line-height: 1.3;
  }

  .popover-divider {
    height: 1px;
    background: var(--divider-hairline);
  }

  .popover-actions {
    display: grid;
    gap: 0.35rem;
  }

  .theme-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 0.2rem 0.1rem;
  }

  .row-label {
    color: var(--text-muted);
    font: 500 0.8rem var(--app-font-body);
  }

  .popover-link,
  .popover-logout {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    width: 100%;
    min-height: 2.35rem;
    padding: 0.45rem 0.55rem;
    border: 0;
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-body);
    font: 600 0.82rem var(--app-font-body);
    text-align: left;
    text-decoration: none;
    cursor: pointer;
    transition: background-color 120ms ease, color 120ms ease;
  }

  .popover-link:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .popover-logout:hover {
    background: var(--state-danger-soft);
    color: var(--state-danger);
  }

  .popover-link:focus-visible,
  .popover-logout:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  @media (prefers-reduced-motion: reduce) {
    .dock-credits,
    .dock-trigger,
    .dock-chevron,
    .presence-option,
    .popover-link,
    .popover-logout {
      transition: none;
    }
  }
</style>
