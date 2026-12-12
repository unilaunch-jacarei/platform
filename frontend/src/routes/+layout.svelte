<script lang="ts">
  import type { Snippet } from "svelte";
  import { page } from "$app/state";
  import favicon from "#lib/assets/favicon.svg";
  import NotificationBell from "#lib/components/molecules/NotificationBell/NotificationBell.svelte";
  import { authorInitial } from "#lib/social.ts";
  import type { LayoutData } from "./$types";
  import "@unilaunch/ui/styles/themes.css";
  import "@unilaunch/ui/styles/typography.css";
  import "@unilaunch/ui/styles/radius.css";
  import "@unilaunch/ui/styles/shadow.css";
  import "#lib/styles/globals.css";

  // Tipagem recomendada no Svelte 5 usando Snippet
  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  let identidade = $derived(
    data.user ? { id: data.user.id, nome: data.user.nome, email: data.user.email } : null,
  );
  let inicial = $derived(identidade ? authorInitial(identidade) : "?");
  let titulo = $derived(tituloDaRota(page.url.pathname));

  function tituloDaRota(pathname: string) {
    if (pathname.startsWith("/acompanhamento")) return "Acompanhamento";
    if (pathname.startsWith("/conquistas")) return "Conquistas";
    if (pathname.startsWith("/comunidade")) return "Comunidade";
    if (pathname.startsWith("/notificacoes")) return "Notificações";
    if (pathname.startsWith("/perfil")) return "Perfil";
    if (pathname.startsWith("/dashboard")) return "Dashboard";
    if (pathname.startsWith("/configuracoes")) return "Configurações";
    return "Kanban";
  }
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
    <strong class="topbar-title">
      {titulo}
    </strong>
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
        <span aria-hidden="true">{inicial}</span>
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
    justify-content: space-between;
    min-height: 4.4rem;
    box-sizing: border-box;
    padding: 0.85rem 1.85rem;
    background: #090b1d;
    color: var(--foreground);
    border-bottom: 1px solid var(--border);
  }

  .logo {
    color: #dfe4f3;
    font-family: var(--app-font-display);
    font-weight: 800;
    text-decoration: none;
  }

  .primary-nav {
    display: flex;
    min-width: 0;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    margin-left: 1.2rem;
  }

  .primary-nav a {
    border-radius: 0.55rem;
    padding: 0.4rem 0.65rem;
    color: #7785a3;
    font-size: 0.78rem;
    font-weight: 700;
    text-decoration: none;
  }

  .primary-nav a:hover,
  .primary-nav a.active {
    background: #141a35;
    color: #e7eaf6;
  }

  .topbar-title {
    margin-left: auto;
    margin-right: 0.85rem;
    padding-left: 0.75rem;
    color: #f2f3fb;
    font-family: var(--app-font-display);
    font-size: 0.95rem;
    white-space: nowrap;
  }

  .profile-area { display: flex; align-items: center; gap: 0.65rem; }
  @media (max-width: 1100px) {
    .topbar-title { display: none; }
  }

  @media (max-width: 1000px) {
    .primary-nav { gap: 0.15rem; }
    .primary-nav a { padding-inline: 0.45rem; }
  }

  @media (max-width: 900px) {
    .primary-nav { margin-left: auto; margin-right: 1rem; }
  }

  @media (max-width: 620px) {
    .topbar { flex-wrap: wrap; gap: .65rem; padding-inline: 1rem; }
    .primary-nav { order: 1; flex-basis: 100%; flex-wrap: wrap; margin: 0; }
  }

  .avatar {
    display: grid;
    width: 2.5rem;
    height: 2.5rem;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: #7351ed;
    color: #fff;
    text-decoration: none;
    font: 800 .9rem var(--app-font-display);
  }

  .avatar:hover,
  .avatar[aria-current="page"] {
    box-shadow: var(--glow-primary);
  }

  .sair {
    border: 1px solid var(--border);
    border-radius: 0.55rem;
    padding: 0.4rem 0.65rem;
    background: transparent;
    color: #9aa6c2;
    cursor: pointer;
    font: 700 0.78rem var(--app-font-body);
  }

  .sair:hover {
    background: #141a35;
    color: #e7eaf6;
  }

  .avatar:focus-visible,
  .sair:focus-visible {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }
</style>
