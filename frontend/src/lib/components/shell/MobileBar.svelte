<script lang="ts">
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";
  import { initials, projectTone } from "#lib/palette.ts";
  import {
    derivePresence,
    PRESENCA_OPTIONS,
    presencaStatusLabel,
    type PresencaPreference
  } from "#lib/presenca.ts";
  import { choosePresenca, useLocalPresenca } from "#lib/presenca-client.svelte.ts";
  import { formatNumber } from "#lib/formatters.ts";
  import { buildOportunidadesHref, buildPresencaHeartbeat, isShellNavActive } from "#lib/shell.ts";

  type MobileBarProps = {
    user: { nome: string; email: string; papelConta: PapelConta; isSuperuser: boolean };
    projetos: { id: string; title: string }[];
    activeBoardId: string | null;
    activePonto: { boardId: string; boardTitle: string | null } | null;
    section: string;
    pathname: string;
    creditosSaldo?: number | null;
  };

  let {
    user,
    projetos,
    activeBoardId,
    activePonto,
    section,
    pathname,
    creditosSaldo = null
  }: MobileBarProps = $props();

  let open = $state(false);
  let moreBtnEl = $state<HTMLButtonElement | null>(null);
  let menuEl: HTMLDialogElement;
  let closeBtnEl: HTMLButtonElement;
  let logoutBtnEl: HTMLButtonElement;

  let displayName = $derived(user.nome.trim() || user.email);
  let activeProject = $derived(
    activeBoardId ? (projetos.find((p) => p.id === activeBoardId) ?? null) : null
  );
  let canViewQuadro = $derived(user.papelConta !== "cliente");

  let headerTitle = $derived.by(() => {
    if (activeProject) return activeProject.title;
    if (section === "oportunidades") return "Oportunidades";
    if (section === "perfil") return "Currículo Vivo";
    if (section === "pessoas") return "Currículo Vivo";
    if (section === "badges") return "Badges";
    if (section === "loja") return "Loja";
    if (section === "auditoria") return "Auditoria";
    return "UniLaunch";
  });

  let creditosLabel = $derived(
    creditosSaldo === null ? "—" : formatNumber(creditosSaldo)
  );

  const getPreferencia = useLocalPresenca();
  let preferencia = $derived(getPreferencia());
  let derivedPresence = $derived(
    derivePresence({ preference: preferencia, activePonto, pathname })
  );
  let presence = $derived(derivedPresence.state);
  let presenceLabel = $derived(presencaStatusLabel(derivedPresence));

  function openMenu() {
    menuEl.showModal();
    open = true;
    closeBtnEl.focus();
  }

  function closeMenu(restoreFocus = true) {
    if (!menuEl.open) return;
    menuEl.close();
    open = false;
    if (restoreFocus) moreBtnEl?.focus();
  }

  function handleMenuCancel(event: Event) {
    event.preventDefault();
    closeMenu();
  }

  function handleMenuKeydown(event: KeyboardEvent) {
    if (event.key !== "Tab") return;

    if (event.shiftKey && event.target === closeBtnEl) {
      event.preventDefault();
      logoutBtnEl.focus();
    } else if (!event.shiftKey && event.target === logoutBtnEl) {
      event.preventDefault();
      closeBtnEl.focus();
    }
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
      // Mantém localStorage em falha de rede.
    }

    if (typeof document === "undefined" || document.visibilityState === "visible") {
      try {
        await fetch("/api/presenca/ping", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(buildPresencaHeartbeat({ pathname, activePonto }))
        });
      } catch {
        // Best-effort.
      }
    }
  }

  let isActive = (key: string) => isShellNavActive(key, section, activeBoardId);

  $effect(() => {
    const mobile = window.matchMedia("(max-width: 900px)");
    const handleViewportChange = (event: MediaQueryListEvent) => {
      if (!event.matches) closeMenu(false);
    };
    mobile.addEventListener("change", handleViewportChange);
    return () => mobile.removeEventListener("change", handleViewportChange);
  });
</script>

<!-- Header compacto fixo no topo (mobile only) -->
<header class="mobile-top">
  <a class="top-brand" href="/" aria-label="UniLaunch — Início">
    <span class="top-mark" aria-hidden="true">U</span>
    <span class="top-title">{headerTitle}</span>
  </a>
  <div class="top-actions">
    <ThemeToggle variant="icon" />
    <a class="top-avatar" href="/perfil" aria-label={`Meu Currículo Vivo (${displayName})`}>
      <Avatar name={displayName} size="xs" {presence} decorative />
    </a>
  </div>
</header>

<!-- Sheet / drawer acessível -->
<dialog
  class="sheet-panel"
  id="mobile-menu"
  bind:this={menuEl}
  aria-label="Menu e Projetos"
  oncancel={handleMenuCancel}
  onkeydown={handleMenuKeydown}
  onclick={(event) => {
    if (event.target === menuEl) closeMenu();
  }}
>
  <div class="sheet-content">
    <div class="sheet-handle" aria-hidden="true"></div>

    <header class="sheet-identity">
      <Avatar name={displayName} size="md" {presence} decorative />
      <div class="identity-copy">
        <strong>{displayName}</strong>
        <span class="identity-role">{papelContaLabel(user.papelConta)}</span>
        <span class="identity-status">{presenceLabel}</span>
      </div>
      <button
        type="button"
        class="sheet-close"
        bind:this={closeBtnEl}
        aria-label="Fechar menu"
        onclick={() => closeMenu()}
      >
        <Icon name="x" size={18} />
      </button>
    </header>

    <fieldset class="presence-group">
      <legend>Sua Presença</legend>
      <div class="presence-pills">
        {#each PRESENCA_OPTIONS as option (option.value)}
          <label class="presence-pill" class:selected={preferencia === option.value}>
            <input
              type="radio"
              name="mobile-presenca"
              value={option.value}
              checked={preferencia === option.value}
              onchange={() => selectPresenca(option.value)}
            />
            <span class="dot {option.value}" aria-hidden="true"></span>
            <span>{option.label}</span>
          </label>
        {/each}
      </div>
    </fieldset>

    <section class="sheet-section" aria-label="Explorar">
      <h2>Explorar</h2>
      <ul class="menu-links">
        <li>
          <a
            href="/badges"
            class:active={isActive("badges")}
            aria-current={isActive("badges") ? "page" : undefined}
            onclick={() => closeMenu(false)}
          >
            <Icon name="award" size={17} />
            <span>Badges</span>
          </a>
        </li>
        <li>
          <a
            href="/loja"
            class:active={isActive("loja")}
            aria-current={isActive("loja") ? "page" : undefined}
            onclick={() => closeMenu(false)}
          >
            <Icon name="store" size={17} />
            <span>Loja</span>
            <span class="sheet-saldo tabular-nums">
              <Icon name="coins" size={13} />
              <span>{creditosLabel}</span>
            </span>
          </a>
        </li>
      </ul>
    </section>

    {#if activeBoardId}
      <section class="sheet-section" aria-label="Seções do Projeto">
        <h2>Seções do Projeto</h2>
        <ul class="menu-links">
          {#if canViewQuadro}
            <li>
              <a
                href={`/projetos/${activeBoardId}/quadro`}
                class:active={section === "quadro"}
                aria-current={section === "quadro" ? "page" : undefined}
                onclick={() => closeMenu(false)}
              >
                <Icon name="board" size={17} />
                <span>Quadro</span>
              </a>
            </li>
          {/if}
            <li>
              <a
                href={`/projetos/${activeBoardId}/metricas`}
                class:active={section === "metricas"}
                aria-current={section === "metricas" ? "page" : undefined}
                onclick={() => closeMenu(false)}
              >
                <Icon name="chart" size={17} />
                <span>Métricas</span>
              </a>
            </li>
            <li>
              <a
                href={buildOportunidadesHref(activeBoardId)}
                class:active={section === "oportunidades"}
                aria-current={section === "oportunidades" ? "page" : undefined}
                onclick={() => closeMenu(false)}
              >
                <Icon name="briefcase" size={17} />
                <span>Vagas do Projeto</span>
              </a>
            </li>
        </ul>
      </section>
    {/if}

    <section class="sheet-section" aria-label="Projetos">
      <h2>Projetos</h2>
      {#if projetos.length > 0}
        <ul class="menu-links">
          {#each projetos as projeto (projeto.id)}
            {@const tone = projectTone(projeto.id)}
            {@const hasPonto = activePonto?.boardId === projeto.id}
            <li>
              <a
                href={`/projetos/${projeto.id}`}
                class:active={activeBoardId === projeto.id}
                onclick={() => closeMenu(false)}
              >
                <span
                  class="mini-squircle"
                  style:--squircle-bg={tone.bgVar}
                  style:--squircle-fg={tone.fgVar}
                  aria-hidden="true"
                >
                  {initials(projeto.title)}
                </span>
                <span class="project-label">{projeto.title}</span>
                {#if hasPonto}
                  <span class="ponto-tag">Ponto ativo</span>
                {/if}
              </a>
            </li>
          {/each}
        </ul>
      {:else}
        <p class="empty">Nenhum Projeto por aqui ainda.</p>
      {/if}
    </section>

    {#if user.isSuperuser}
      <section class="sheet-section" aria-label="Moderação">
        <ul class="menu-links">
          <li>
            <a
              href="/auditoria/evidencias"
              class:active={section === "auditoria"}
              onclick={() => closeMenu(false)}
            >
              <Icon name="shield" size={17} />
              <span>Auditoria</span>
            </a>
          </li>
        </ul>
      </section>
    {/if}

    <footer class="sheet-footer">
      <ThemeToggle variant="pill" />
      <form method="POST" action="/logout">
        <button type="submit" class="logout" bind:this={logoutBtnEl}>
          <Icon name="logout" size={16} />
          <span>Sair</span>
        </button>
      </form>
    </footer>
  </div>
</dialog>

<!-- Barra inferior fixa (mobile only) -->
<nav class="mobile-bar" aria-label="Navegação principal no celular">
  <ul class="primary">
    <li>
      <a
        href="/"
        class:active={isActive("inicio") && !activeBoardId}
        aria-current={isActive("inicio") && !activeBoardId ? "page" : undefined}
      >
        <Icon name="home" size={20} />
        <span>Início</span>
      </a>
    </li>
    <li>
      <a
        href="/oportunidades"
        class:active={isActive("oportunidades")}
        aria-current={isActive("oportunidades") ? "page" : undefined}
      >
        <Icon name="compass" size={20} />
        <span>Oportunidades</span>
      </a>
    </li>
    <li>
      <a
        href="/perfil"
        class:active={isActive("perfil")}
        aria-current={isActive("perfil") ? "page" : undefined}
      >
        <Icon name="user" size={20} />
        <span>Perfil</span>
      </a>
    </li>
    <li>
      <button
        type="button"
        class="more"
        class:active={open || isActive("badges") || isActive("loja")}
        bind:this={moreBtnEl}
        aria-expanded={open}
        aria-controls="mobile-menu"
        aria-haspopup="dialog"
        onclick={openMenu}
      >
        <Icon name={open ? "x" : "menu"} size={20} />
        <span>Mais</span>
      </button>
    </li>
  </ul>
</nav>

<style>
  /* Mobile-only: no desktop o rail esquerdo cobre toda a navegação. */
  .mobile-top,
  .mobile-bar,
  .sheet-panel {
    display: none;
  }

  @media (max-width: 900px) {
    .mobile-top {
      position: sticky;
      top: 0;
      z-index: 25;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      height: var(--mobile-header-height);
      padding: 0.45rem 0.9rem;
      border-bottom: 1px solid var(--rail-border);
      background: var(--rail-bg);
      color: var(--rail-fg-strong);
      box-sizing: border-box;
    }

    .top-brand {
      display: flex;
      align-items: center;
      gap: 0.55rem;
      min-width: 0;
      color: inherit;
      text-decoration: none;
    }

    .top-mark {
      display: grid;
      width: 1.8rem;
      height: 1.8rem;
      flex: 0 0 auto;
      place-items: center;
      border-radius: 0.55rem;
      background: var(--brand);
      color: var(--brand-fg);
      font: 800 0.9rem var(--app-font-display);
    }

    .top-title {
      overflow: hidden;
      font: 700 0.95rem var(--app-font-display);
      letter-spacing: -0.02em;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .top-actions {
      display: flex;
      align-items: center;
      gap: 0.5rem;
      flex: 0 0 auto;
    }

    .top-avatar {
      display: inline-grid;
      place-items: center;
      min-width: 2.75rem;
      min-height: 2.75rem;
      border-radius: 50%;
    }

    .top-avatar:focus-visible {
      outline: none;
      box-shadow: var(--focus-ring);
    }

    .mobile-bar {
      display: block;
      position: fixed;
      z-index: 35;
      right: 0;
      bottom: 0;
      left: 0;
      border-top: 1px solid var(--rail-border);
      background: var(--dock-bg);
      color: var(--rail-fg);
      padding-bottom: env(safe-area-inset-bottom, 0);
    }

    .sheet-panel::backdrop {
      background: var(--ul-black-alpha-60);
    }

    .sheet-panel[open] {
      display: block;
      position: fixed;
      top: auto;
      right: 0;
      bottom: calc(3.75rem + env(safe-area-inset-bottom, 0));
      left: 0;
      width: auto;
      max-width: none;
      max-height: 72vh;
      margin: 0;
      overflow-y: auto;
      overscroll-behavior: contain;
      padding: 0;
      border: 0;
      border-top: 1px solid var(--border-strong);
      border-radius: 1rem 1rem 0 0;
      background: var(--surface-card);
      color: var(--text-body);
      box-shadow: var(--shadow-popover);
    }
  }

  .sheet-content {
    display: grid;
    gap: 1rem;
    padding: 0.65rem 1rem 1rem;
  }

  .primary {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .primary a,
  .primary button {
    position: relative;
    display: grid;
    place-items: center;
    gap: 0.2rem;
    width: 100%;
    min-height: 3.35rem;
    border: 0;
    padding: 0.45rem 0.25rem;
    background: transparent;
    color: var(--rail-fg-muted);
    font: 600 0.68rem/1.15 var(--app-font-body);
    text-decoration: none;
    cursor: pointer;
    transition: color 140ms ease, background-color 140ms ease;
  }

  .primary a.active,
  .primary button.active {
    color: var(--rail-active-fg);
  }

  .primary a.active::before,
  .primary button.active::before {
    content: "";
    position: absolute;
    top: 0;
    left: 25%;
    right: 25%;
    height: 2px;
    border-radius: 0 0 999px 999px;
    background: var(--brand-strong);
  }

  .primary a:focus-visible,
  .primary button:focus-visible {
    outline: none;
    box-shadow: inset var(--focus-ring);
  }

  .sheet-handle {
    justify-self: center;
    width: 2.5rem;
    height: 0.25rem;
    border-radius: 999px;
    background: var(--border-strong);
  }

  .sheet-identity {
    display: flex;
    align-items: center;
    gap: 0.7rem;
  }

  .identity-copy {
    display: grid;
    gap: 0.1rem;
    min-width: 0;
    flex: 1 1 auto;
  }

  .identity-copy strong {
    overflow: hidden;
    color: var(--text-strong);
    font: 700 0.92rem var(--app-font-display);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .identity-role,
  .identity-status {
    color: var(--text-muted);
    font-size: 0.76rem;
  }

  .sheet-close {
    display: grid;
    width: 2.75rem;
    height: 2.75rem;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
  }

  .sheet-close:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .sheet-close:focus-visible,
  .presence-pill:has(input:focus-visible) {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .presence-group {
    display: grid;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    border: 0;
  }

  .presence-group legend,
  h2 {
    margin: 0;
    color: var(--text-muted);
    font: 600 0.78rem var(--app-font-body);
  }

  .presence-pills {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.4rem;
  }

  .presence-pill {
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-height: 2.75rem;
    padding: 0.35rem 0.5rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-body);
    font: 600 0.76rem var(--app-font-body);
    cursor: pointer;
  }

  .presence-pill.selected {
    border-color: var(--brand-strong);
    background: var(--brand-soft);
    color: var(--text-strong);
  }

  .presence-pill input {
    position: absolute;
    opacity: 0;
    pointer-events: none;
  }

  .dot {
    width: 0.5rem;
    height: 0.5rem;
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

  .sheet-section {
    display: grid;
    gap: 0.4rem;
  }

  .menu-links {
    display: grid;
    gap: 0.25rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .menu-links a {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    min-height: 2.75rem;
    padding: 0.45rem 0.65rem;
    border-radius: var(--app-radius-sm);
    color: var(--text-body);
    font: 600 0.86rem var(--app-font-body);
    text-decoration: none;
  }

  .menu-links a:hover,
  .menu-links a.active {
    background: var(--rail-hover);
    color: var(--text-strong);
  }

  .mini-squircle {
    display: grid;
    width: 1.75rem;
    height: 1.75rem;
    flex: 0 0 auto;
    place-items: center;
    border-radius: 0.5rem;
    background: var(--squircle-bg, var(--surface-card-raised));
    color: var(--squircle-fg, var(--text-strong));
    font: 700 0.72rem var(--app-font-display);
  }

  .project-label {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sheet-saldo {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    margin-left: auto;
    color: var(--text-muted);
    font: 600 0.72rem/1.2 var(--app-font-mono);
    white-space: nowrap;
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  .ponto-tag {
    color: var(--presence-focused);
    font: 600 0.7rem var(--app-font-body);
  }

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.78rem;
  }

  .sheet-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.65rem;
    padding-top: 0.75rem;
    border-top: 1px solid var(--divider-hairline);
  }

  .logout {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    min-height: 2.75rem;
    padding: 0.45rem 0.8rem;
    border: 1px solid var(--border);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-muted);
    font: 600 0.8rem var(--app-font-body);
    cursor: pointer;
  }

  .logout:hover {
    background: var(--state-danger-soft);
    color: var(--state-danger);
  }

  @media (prefers-reduced-motion: reduce) {
    .primary a,
    .primary button {
      transition: none;
    }
  }
</style>
