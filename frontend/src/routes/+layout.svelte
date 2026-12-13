<script lang="ts">
  import type { Snippet } from "svelte";
  import { page } from "$app/state";
  import favicon from "#lib/assets/favicon.svg";
  import NotificationBell from "#lib/components/molecules/NotificationBell/NotificationBell.svelte";
  import ImagemDePerfil from "#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte";
  import type { LayoutData } from "./$types";
  import "@unilaunch/ui/styles/themes.css";
  import "@unilaunch/ui/styles/typography.css";
  import "@unilaunch/ui/styles/radius.css";
  import "@unilaunch/ui/styles/shadow.css";
  import "#lib/styles/globals.css";

  // Tipagem recomendada no Svelte 5 usando Snippet
  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  let identidade = $derived(
    data.user
      ? {
          id: data.user.id,
          nome: data.user.nome,
          email: data.user.email,
          imagem: data.user.imagem ?? null,
        }
      : null,
  );
</script>

<svelte:head>
  <link rel="icon" href={favicon} />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link
    rel="preconnect"
    href="https://fonts.gstatic.com"
    crossorigin="anonymous"
  />
  <link
    rel="stylesheet"
    href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap"
  />
</svelte:head>

{#if data.userId}
  <header class="topbar">
    <a class="logo" href="/">UniLaunch</a>
    <nav class="primary-nav" aria-label="Navegação principal">
      <a href="/projetos" class:active={page.url.pathname.startsWith("/projetos")}> Projetos </a>
      <a href="/" class:active={page.url.pathname === "/"}>Kanban</a>
      <a href="/dashboard" class:active={page.url.pathname.startsWith("/dashboard")}> Dashboard </a>
      <a href="/acompanhamento" class:active={page.url.pathname.startsWith("/acompanhamento")}>
        Acompanhamento
      </a>
      <a href="/conquistas" class:active={page.url.pathname.startsWith("/conquistas")}>
        Conquistas
      </a>
      <a href="/comunidade" class:active={page.url.pathname.startsWith("/comunidade")}>
        Comunidade
      </a>
      <a href="/perfil" class:active={page.url.pathname.startsWith("/perfil")}> Perfil </a>
      <a href="/configuracoes" class:active={page.url.pathname.startsWith("/configuracoes")}>
        Configurações
      </a>
    </nav>
    <div class="profile-area">
      <NotificationBell
        unread={data.notificacoesNaoLidas}
        active={page.url.pathname.startsWith("/notificacoes")}
      />
      <a
        class="avatar"
        href="/perfil"
        aria-label="Abrir meu Perfil"
        aria-current={page.url.pathname.startsWith("/perfil") ? "page" : undefined}
      >
        {#if identidade}
          <ImagemDePerfil
            nome={identidade.nome}
            email={identidade.email}
            imagem={identidade.imagem}
            tamanho={64}
            classe="h-full w-full"
          />
        {:else}
          <span aria-hidden="true">?</span>
        {/if}
      </a>
      <form method="POST" action="/logout">
        <button type="submit" class="sair" aria-label="Sair da conta" title="Sair">Sair</button>
      </form>
    </div>
  </header>
{/if}

{@render children()}

<style>
  .topbar {
    position: relative;
    display: flex;
    align-items: center;
    gap: 1rem;
    min-height: 4rem;
    box-sizing: border-box;
    padding: 0 1.5rem;
    background: var(--topbar-bg);
    color: var(--foreground);
    border-bottom: 1px solid var(--border);
    backdrop-filter: blur(12px);
  }

  .logo {
    color: var(--foreground);
    font-family: var(--app-font-display);
    font-size: 1rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    text-decoration: none;
    white-space: nowrap;
  }

  .primary-nav {
    display: flex;
    min-width: 0;
    flex: 1;
    align-items: stretch;
    gap: 0.1rem;
    overflow-x: auto;
    scrollbar-width: none;
  }

  .primary-nav::-webkit-scrollbar {
    display: none;
  }

  .primary-nav a {
    display: flex;
    align-items: center;
    border-bottom: 2px solid transparent;
    padding: 0.35rem 0.6rem;
    color: var(--muted-foreground);
    font-size: 0.78rem;
    font-weight: 600;
    text-decoration: none;
    white-space: nowrap;
  }

  .primary-nav a:hover {
    color: var(--foreground);
  }

  .primary-nav a.active {
    border-bottom-color: var(--primary);
    color: var(--foreground);
  }

  .profile-area {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-left: auto;
  }

  .avatar {
    display: grid;
    width: 2.25rem;
    height: 2.25rem;
    place-items: center;
    overflow: hidden;
    border-radius: 50%;
    background: var(--primary);
    color: var(--primary-foreground);
    text-decoration: none;
    font: 800 0.85rem var(--app-font-display);
  }

  .sair {
    border: 0;
    padding: 0.35rem 0;
    background: transparent;
    color: var(--muted-foreground);
    cursor: pointer;
    font: 600 0.76rem var(--app-font-body);
  }

  .sair:hover {
    color: var(--foreground);
  }

  .avatar:focus-visible,
  .sair:focus-visible,
  .primary-nav a:focus-visible,
  .logo:focus-visible {
    outline: 2px solid var(--primary);
    outline-offset: 2px;
  }

  @media (max-width: 900px) {
    .topbar {
      flex-wrap: wrap;
      gap: 0.5rem 1rem;
      padding-block: 0.65rem;
    }

    .primary-nav {
      order: 2;
      flex-basis: 100%;
    }
  }
</style>
