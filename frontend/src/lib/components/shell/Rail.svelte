<script lang="ts">
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";
  import PresencaRail from "#lib/components/shell/PresencaRail.svelte";
  import type { PapelConta } from "#lib/papel-conta.ts";
  import type { ProjetoOption } from "#lib/projeto.ts";
  import type { PresencaPreference } from "#lib/presenca.ts";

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
    presenca: PresencaPreference;
  };

  let { user, projetos, activeBoardId, activePonto, section, pathname, presenca }: RailProps =
    $props();

  let secondaryLinks = $derived([
    { href: "/perfil", label: "Currículo Vivo", key: "perfil" },
    { href: "/oportunidades", label: "Oportunidades", key: "oportunidades" },
    { href: "/", label: "Meus projetos", key: "meus-projetos" }
  ]);

  let isActive = (key: string) => section === key;
</script>

<aside class="rail" aria-label="Navegação pessoal">
  <a class="brand" href="/" aria-label="Início — UniLaunch">
    <span class="brand-mark" aria-hidden="true">U</span>
    <span class="brand-name">UniLaunch</span>
  </a>

  <PresencaRail {user} {activePonto} {pathname} />

  <nav class="rail-nav" aria-label="Destinos">
    <span class="nav-heading">Navegar</span>
    <ul>
      {#each secondaryLinks as link (link.key)}
        <li>
          <a
            href={link.href}
            class:active={isActive(link.key)}
            aria-current={isActive(link.key) ? "page" : undefined}
          >
            {link.label}
          </a>
        </li>
      {/each}
    </ul>
  </nav>

  {#if user.isSuperuser}
    <nav class="rail-nav" aria-label="Moderação">
      <span class="nav-heading">Moderação</span>
      <ul>
        <li>
          <a
            href="/auditoria/evidencias"
            class:active={isActive("auditoria")}
            aria-current={isActive("auditoria") ? "page" : undefined}
          >
            Auditoria de Evidências
          </a>
        </li>
      </ul>
    </nav>
  {/if}

  <nav class="rail-nav projects" aria-label="Projetos">
    <span class="nav-heading">Projetos</span>
    {#if projetos.length > 0}
      <ul>
        {#each projetos as projeto (projeto.id)}
          <li>
            <a
              href={`/projetos/${projeto.id}`}
              class:active={activeBoardId === projeto.id}
              aria-current={activeBoardId === projeto.id ? "page" : undefined}
            >
              <span class="dot" aria-hidden="true"></span>
              <span class="project-name">{projeto.title}</span>
            </a>
          </li>
        {/each}
      </ul>
    {:else}
      <p class="empty">Nenhum Projeto por aqui ainda.</p>
    {/if}
  </nav>

  <footer class="rail-footer">
    <ThemeToggle variant="pill" />
    <form method="POST" action="/logout">
      <button type="submit" class="logout" aria-label="Sair da conta" title="Sair">
        Sair
      </button>
    </form>
  </footer>
</aside>

<style>
  .rail {
    position: sticky;
    top: 0;
    display: flex;
    height: 100vh;
    min-height: 0;
    box-sizing: border-box;
    flex-direction: column;
    gap: 1rem;
    padding: 0.95rem 0.8rem 0.9rem;
    border-right: 1px solid var(--rail-border);
    background: var(--rail-bg);
    color: var(--rail-fg);
    overflow-y: auto;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    padding: 0.15rem 0.35rem;
    color: var(--rail-fg-strong);
    font: 800 0.98rem var(--app-font-display);
    letter-spacing: -0.03em;
    text-decoration: none;
  }

  .brand:hover {
    color: var(--rail-fg-strong);
  }

  .brand-mark {
    display: grid;
    width: 1.7rem;
    height: 1.7rem;
    place-items: center;
    border-radius: 0.55rem;
    background: var(--brand);
    color: var(--brand-fg);
    font-size: 0.82rem;
  }

  .rail-nav {
    display: grid;
    gap: 0.35rem;
  }

  .nav-heading {
    padding: 0 0.45rem;
    color: var(--rail-fg-muted);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .rail-nav ul {
    display: grid;
    gap: 0.15rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .rail-nav a {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    border-radius: 0.6rem;
    padding: 0.5rem 0.55rem;
    color: var(--rail-fg);
    font: 600 0.78rem var(--app-font-display);
    text-decoration: none;
    transition: background 0.15s, color 0.15s;
  }

  .rail-nav a:hover {
    background: var(--rail-hover);
    color: var(--rail-fg-strong);
  }

  .rail-nav a.active {
    background: var(--rail-active);
    color: var(--rail-active-fg);
  }

  .projects {
    min-height: 0;
  }

  .project-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .dot {
    width: 0.42rem;
    height: 0.42rem;
    flex: 0 0 auto;
    border-radius: 50%;
    background: var(--rail-fg-muted);
  }

  .active .dot {
    background: var(--brand-strong);
  }

  .empty {
    margin: 0;
    padding: 0 0.45rem;
    color: var(--text-subtle);
    font-size: 0.72rem;
  }

  .rail-footer {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-top: auto;
    padding-top: 0.75rem;
    border-top: 1px solid var(--rail-border);
  }

  .logout {
    border: 1px solid var(--border);
    border-radius: 0.7rem;
    padding: 0.45rem 0.6rem;
    background: transparent;
    color: var(--text-muted);
    font: 700 0.74rem var(--app-font-display);
    cursor: pointer;
  }

  .logout:hover {
    background: var(--rail-hover);
    color: var(--text-strong);
  }

  @media (max-width: 900px) {
    .rail {
      position: static;
      height: auto;
      border-right: 0;
      border-bottom: 1px solid var(--rail-border);
    }
  }
</style>
