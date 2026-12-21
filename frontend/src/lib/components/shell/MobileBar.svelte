<script lang="ts">
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import { papelContaLabel, type PapelConta } from "#lib/papel-conta.ts";
  import { derivePresence, presencaStatusLabel, type PresencaPreference } from "#lib/presenca.ts";
  import { useLocalPresenca } from "#lib/presenca-client.svelte.ts";

  type MobileBarProps = {
    user: { nome: string; email: string; papelConta: PapelConta; isSuperuser: boolean };
    projetos: { id: string; title: string }[];
    activeBoardId: string | null;
    activePonto: { boardId: string; boardTitle: string | null } | null;
    section: string;
    pathname: string;
    presenca: PresencaPreference;
  };

  let {
    user,
    projetos,
    activeBoardId,
    activePonto,
    section,
    pathname,
    presenca: initialPresenca
  }: MobileBarProps = $props();

  let open = $state(false);
  let displayName = $derived(user.nome || user.email);

  // Mesma hierarquia do rail: Ponto ativo > rota; Invisível esconde a atividade.
  let preferencia = useLocalPresenca();
  let derivedPresence = $derived(
    derivePresence({ preference: preferencia, activePonto, pathname })
  );
  let presence = $derived(derivedPresence.state);
  let presenceLabel = $derived(presencaStatusLabel(derivedPresence));

  function close() {
    open = false;
  }

  function toggleMenu() {
    open = !open;
  }

  let isActive = (key: string) => section === key;
</script>

<nav class="mobile-bar" aria-label="Navegação principal no celular">
  <ul class="primary">
    <li>
      <a
        href="/"
        class:active={isActive("inicio")}
        aria-current={isActive("inicio") ? "page" : undefined}
      >
        <span class="glyph" aria-hidden="true">⌂</span>
        Início
      </a>
    </li>
    <li>
      <a
        href="/oportunidades"
        class:active={isActive("oportunidades")}
        aria-current={isActive("oportunidades") ? "page" : undefined}
      >
        <span class="glyph" aria-hidden="true">◇</span>
        Oportunidades
      </a>
    </li>
    <li>
      <a
        href="/perfil"
        class:active={isActive("perfil")}
        aria-current={isActive("perfil") ? "page" : undefined}
      >
        <span class="glyph" aria-hidden="true">☺</span>
        Perfil
      </a>
    </li>
    <li>
      <button
        type="button"
        class="more"
        aria-expanded={open}
        aria-controls="mobile-menu"
        onclick={toggleMenu}
      >
        <span class="glyph" aria-hidden="true">☰</span>
        Mais
      </button>
    </li>
  </ul>

  {#if open}
    <div class="menu-panel" id="mobile-menu" role="dialog" aria-label="Menu">
      <header class="menu-identity">
        <strong>{displayName}</strong>
        <span>{papelContaLabel(user.papelConta)}</span>
        <PresenceDot state={presence} label={presenceLabel} />
      </header>

      <section aria-label="Projetos">
        <h2>Projetos</h2>
        {#if projetos.length > 0}
          <ul class="menu-links">
            {#each projetos as projeto (projeto.id)}
              <li>
                <a
                  href={`/projetos/${projeto.id}`}
                  class:active={activeBoardId === projeto.id}
                  onclick={close}
                >
                  {projeto.title}
                </a>
              </li>
            {/each}
          </ul>
        {:else}
          <p class="empty">Nenhum Projeto por aqui ainda.</p>
        {/if}
      </section>

      {#if activeBoardId}
        <!-- Dentro do Projeto: as duas únicas seções (desktop usa as abas do cabeçalho). -->
        <section aria-label="Seções do Projeto">
          <h2>Seções do Projeto</h2>
          <ul class="menu-links">
            <li>
              <a
                href={`/projetos/${activeBoardId}/quadro`}
                class:active={section === "quadro"}
                aria-current={section === "quadro" ? "page" : undefined}
                onclick={close}
              >
                Quadro
              </a>
            </li>
            <li>
              <a
                href={`/projetos/${activeBoardId}/metricas`}
                class:active={section === "metricas"}
                aria-current={section === "metricas" ? "page" : undefined}
                onclick={close}
              >
                Métricas
              </a>
            </li>
          </ul>
        </section>
      {/if}

      <section aria-label="Navegar">
        <h2>Navegar</h2>
        <ul class="menu-links">
          <li><a href="/perfil" onclick={close}>Currículo Vivo</a></li>
          {#if user.isSuperuser}
            <li><a href="/auditoria/evidencias" onclick={close}>Auditoria de Evidências</a></li>
          {/if}
        </ul>
      </section>

      <footer class="menu-footer">
        <ThemeToggle variant="pill" />
        <form method="POST" action="/logout">
          <button type="submit" class="logout">Sair</button>
        </form>
      </footer>
    </div>
  {/if}
</nav>

<style>
  .mobile-bar {
    position: fixed;
    z-index: 30;
    right: 0;
    bottom: 0;
    left: 0;
    border-top: 1px solid var(--rail-border);
    background: var(--rail-bg);
    color: var(--rail-fg);
    padding-bottom: env(safe-area-inset-bottom, 0);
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
    display: grid;
    justify-items: center;
    gap: 0.18rem;
    width: 100%;
    border: 0;
    padding: 0.55rem 0.25rem;
    background: transparent;
    color: var(--rail-fg-muted);
    font: 700 0.66rem var(--app-font-display);
    text-decoration: none;
    cursor: pointer;
  }

  .primary a.active {
    color: var(--rail-active-fg);
  }

  .primary a:hover,
  .primary button:hover {
    background: var(--rail-hover);
    color: var(--rail-fg-strong);
  }

  .glyph {
    font-size: 1.05rem;
    line-height: 1;
  }

  .menu-panel {
    display: grid;
    gap: 0.85rem;
    max-height: 70vh;
    box-sizing: border-box;
    overflow-y: auto;
    padding: 0.85rem 1rem 1rem;
    border-top: 1px solid var(--rail-border);
    background: var(--surface-card);
  }

  .menu-identity {
    display: grid;
    gap: 0.2rem;
  }

  .menu-identity strong {
    color: var(--text-strong);
    font: 700 0.85rem var(--app-font-display);
  }

  .menu-identity span {
    color: var(--text-muted);
    font-size: 0.72rem;
  }

  h2 {
    margin: 0 0 0.35rem;
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .menu-links {
    display: grid;
    gap: 0.2rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .menu-links a {
    display: block;
    border-radius: 0.55rem;
    padding: 0.45rem 0.5rem;
    color: var(--text-body);
    font: 600 0.78rem var(--app-font-display);
    text-decoration: none;
  }

  .menu-links a:hover,
  .menu-links a.active {
    background: var(--rail-hover);
    color: var(--text-strong);
  }

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.72rem;
  }

  .menu-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding-top: 0.65rem;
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
</style>
