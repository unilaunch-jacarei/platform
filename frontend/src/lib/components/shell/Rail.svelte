<script lang="ts">
  import Icon, { type IconName } from "#lib/components/atoms/Icon/Icon.svelte";
  import UserDock from "#lib/components/shell/UserDock.svelte";
  import type { PapelConta } from "#lib/papel-conta.ts";
  import { initials, projectTone } from "#lib/palette.ts";
  import type { ProjetoOption } from "#lib/projeto.ts";
  import { buildOportunidadesHref, isShellNavActive } from "#lib/shell.ts";

  type ActivePonto = {
    boardId: string;
    boardTitle: string | null;
    startedAt: string;
  };

  type RailProps = {
    user: { nome: string; email: string; papelConta: PapelConta; isSuperuser: boolean };
    projetos: ProjetoOption[];
    activeBoardId: string | null;
    activePonto: ActivePonto | null;
    section: string;
    pathname: string;
    creditosSaldo: number | null;
  };

  let {
    user,
    projetos,
    activeBoardId,
    activePonto,
    section,
    pathname,
    creditosSaldo
  }: RailProps = $props();

  type NavItem = {
    href: string;
    label: string;
    key: string;
    icon: IconName;
  };

  const navItems: NavItem[] = [
    { href: "/oportunidades", label: "Oportunidades", key: "oportunidades", icon: "compass" },
    { href: "/perfil", label: "Currículo Vivo", key: "perfil", icon: "user" },
    { href: "/badges", label: "Badges", key: "badges", icon: "award" },
    { href: "/loja", label: "Loja", key: "loja", icon: "store" },
    { href: "/auditoria/evidencias", label: "Auditoria", key: "auditoria", icon: "shield" }
  ];

  let activeProject = $derived(
    activeBoardId ? (projetos.find((p) => p.id === activeBoardId) ?? null) : null
  );

  let isHomeActive = $derived(isShellNavActive("inicio", section, activeBoardId));
  let canViewQuadro = $derived(user.papelConta !== "cliente");

  function isNavActive(key: string): boolean {
    return !activeBoardId && isShellNavActive(key, section, activeBoardId);
  }
</script>

<aside class="rail-shell" aria-label="Navegação principal">
  <div class="primary">
    <nav class="project-rail" aria-label="UniLaunch">
      <div class="squircle-row">
        {#if isHomeActive}
          <span class="active-pill" aria-hidden="true"></span>
        {/if}
        <a
          class="squircle brand-squircle"
          class:active={isHomeActive}
          href="/"
          title="UniLaunch — Atividade"
          aria-label="UniLaunch — Atividade"
          aria-current={isHomeActive ? "page" : undefined}
        >
          <span aria-hidden="true">U</span>
        </a>
      </div>

      {#each navItems as item (item.key)}
        {#if item.key !== "auditoria" || user.isSuperuser}
          <a
            class="squircle destination"
            href={item.href}
            title={item.label}
            aria-label={item.label}
            aria-current={isNavActive(item.key) ? "page" : undefined}
          >
            <Icon name={item.icon} size={21} />
          </a>
        {/if}
      {/each}
      <div class="rail-divider" role="separator"></div>

      <ul class="project-list" aria-label="Projetos">
        {#each projetos as projeto (projeto.id)}
          {@const tone = projectTone(projeto.id)}
          {@const isCurrent = activeBoardId === projeto.id}
          {@const hasActivePonto = activePonto?.boardId === projeto.id}
          <li class="squircle-row">
            {#if isCurrent}
              <span class="active-pill" aria-hidden="true"></span>
            {/if}
            <a
              class="squircle project-squircle"
              class:active={isCurrent}
              class:has-ponto={hasActivePonto}
              href={`/projetos/${projeto.id}`}
              style:--squircle-bg={tone.bgVar}
              style:--squircle-fg={tone.fgVar}
              title={hasActivePonto ? `${projeto.title} · Ponto ativo` : projeto.title}
              aria-label={hasActivePonto ? `${projeto.title} — Ponto ativo` : projeto.title}
              aria-current={isCurrent ? "page" : undefined}
            >
              <span aria-hidden="true">{initials(projeto.title)}</span>
              {#if hasActivePonto}
                <span class="ponto-dot" aria-hidden="true"></span>
              {/if}
            </a>
          </li>
        {/each}
      </ul>
    </nav>

    <UserDock {user} {activePonto} {pathname} {creditosSaldo} />
  </div>

  {#if activeBoardId}
    <div class="sidebar">
      <header class="sidebar-header">
        <a class="context-title" href={`/projetos/${activeBoardId}`}>
          <span class="title-text" title={activeProject?.title}>{activeProject?.title ?? "Projeto"}</span>
        </a>
      </header>

      <div class="sidebar-scroll">
        <nav class="sidebar-nav" aria-label="Seções do Projeto">
          <span class="section-label">Projeto</span>
          <ul>
            {#if canViewQuadro}
              <li>
                <a
                  href={`/projetos/${activeBoardId}/quadro`}
                  class:active={section === "quadro"}
                  aria-current={section === "quadro" ? "page" : undefined}
                >
                  <Icon name="board" size={18} />
                  <span>Quadro</span>
                </a>
              </li>
            {/if}
            <li>
              <a
                href={`/projetos/${activeBoardId}/metricas`}
                class:active={section === "metricas"}
                aria-current={section === "metricas" ? "page" : undefined}
              >
                <Icon name="chart" size={18} />
                <span>Métricas</span>
              </a>
            </li>
            <li>
              <a
                href={buildOportunidadesHref(activeBoardId)}
                class:active={section === "oportunidades"}
                aria-current={section === "oportunidades" ? "page" : undefined}
              >
                <Icon name="briefcase" size={18} />
                <span>Vagas do Projeto</span>
              </a>
            </li>
          </ul>
        </nav>
      </div>
    </div>
  {/if}
</aside>

<style>
  .rail-shell {
    position: sticky;
    top: 0;
    display: grid;
    grid-template-columns: 4.5rem minmax(0, 1fr);
    z-index: 20;
    height: 100vh;
    min-height: 0;
    box-sizing: border-box;
    border-right: 1px solid var(--rail-border);
    background: var(--rail-bg);
    color: var(--rail-fg);
  }

  .primary {
    display: flex;
    flex-direction: column;
    min-height: 0;
  }

  .destination {
    color: var(--rail-fg);
  }

  .destination:hover, .destination[aria-current] {
    color: var(--rail-active-fg);
    background: var(--rail-active);
  }

  .project-rail > * {
    flex-shrink: 0;
  }

  .project-rail {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.55rem;
    padding: 0.85rem 0;
    border-right: 1px solid var(--dock-border);
    background: var(--dock-bg);
    overflow-y: auto;
    scrollbar-width: none;
  }

  .project-rail::-webkit-scrollbar {
    display: none;
  }

  .rail-divider {
    width: 1.75rem;
    height: 1px;
    flex: 0 0 auto;
    background: var(--divider-hairline);
  }

  .project-list {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 0.55rem;
    width: 100%;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .squircle-row {
    position: relative;
    display: grid;
    place-items: center;
    width: 100%;
  }

  .active-pill {
    position: absolute;
    left: 0;
    width: 0.24rem;
    height: 1.9rem;
    border-radius: 0 999px 999px 0;
    background: var(--brand-strong);
  }

  .squircle {
    position: relative;
    display: grid;
    width: 2.75rem;
    height: 2.75rem;
    place-items: center;
    border-radius: 1rem;
    text-decoration: none;
    font: 700 0.86rem/1 var(--app-font-display);
    transition:
      border-radius 150ms ease,
      transform 150ms ease,
      box-shadow 150ms ease,
      background-color 150ms ease;
  }

  .squircle:hover,
  .squircle.active {
    border-radius: 0.72rem;
  }

  .squircle:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .brand-squircle {
    background: var(--brand);
    color: var(--brand-fg);
    font-weight: 800;
    font-size: 1rem;
  }

  .project-squircle {
    background: var(--squircle-bg, var(--surface-card-raised));
    color: var(--squircle-fg, var(--text-strong));
  }

  .project-squircle.active {
    box-shadow: 0 0 0 2px var(--brand-strong);
  }

  .project-squircle.has-ponto {
    box-shadow: 0 0 0 2px var(--presence-focused);
  }

  .ponto-dot {
    position: absolute;
    right: -0.15rem;
    bottom: -0.15rem;
    width: 0.72rem;
    height: 0.72rem;
    box-sizing: border-box;
    border: 2px solid var(--dock-bg);
    border-radius: 50%;
    background: var(--presence-focused);
  }

  /* Faixa 2: Sidebar contextual */
  .sidebar {
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    height: 100vh;
    background: var(--rail-bg);
  }

  .sidebar-header {
    display: flex;
    align-items: center;
    min-height: 3.5rem;
    padding: 0 1rem;
    border-bottom: 1px solid var(--rail-border);
    box-sizing: border-box;
  }

  .context-title {
    display: flex;
    align-items: center;
    min-width: 0;
    color: var(--rail-fg-strong);
    font: 700 0.96rem/1.25 var(--app-font-display);
    letter-spacing: -0.02em;
    text-decoration: none;
  }

  .title-text {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .sidebar-scroll {
    display: flex;
    flex: 1 1 auto;
    flex-direction: column;
    gap: 0.9rem;
    min-height: 0;
    padding: 0.85rem 0.65rem;
    overflow-y: auto;
  }

  .sidebar-nav {
    display: grid;
    gap: 0.35rem;
  }

  .section-label {
    padding: 0 0.65rem;
    color: var(--rail-fg-muted);
    font: 600 0.76rem var(--app-font-body);
  }

  .sidebar-nav ul {
    display: grid;
    gap: 0.2rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .sidebar-nav a {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    min-height: 2.5rem;
    padding: 0.45rem 0.65rem;
    box-sizing: border-box;
    border-radius: var(--app-radius-sm);
    color: var(--rail-fg);
    font: 600 0.875rem/1.3 var(--app-font-body);
    text-decoration: none;
    touch-action: manipulation;
    transition: background-color 140ms ease, color 140ms ease;
  }

  .sidebar-nav a:hover {
    background: var(--rail-hover);
    color: var(--rail-fg-strong);
  }

  .sidebar-nav a.active {
    background: var(--rail-active);
    color: var(--rail-active-fg);
  }

  .sidebar-nav a:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  /* Em mobile (<=900px), o rail desktop é 100% oculto. */
  @media (max-width: 900px) {
    .rail-shell {
      display: none !important;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .squircle,
    .sidebar-nav a {
      transition: none;
    }
  }
</style>
