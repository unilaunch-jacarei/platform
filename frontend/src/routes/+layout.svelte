<script lang="ts">
  import type { Snippet } from "svelte";
  import { onMount } from "svelte";
  import { page } from "$app/state";
  import favicon from "#lib/assets/favicon.svg";
  import ThemeToggle from "#lib/components/atoms/ThemeToggle/ThemeToggle.svelte";
  import { initTheme } from "#lib/theme.ts";
  import type { LayoutData } from "./$types";
  import "#lib/styles/globals.css";

  // Tipagem recomendada no Svelte 5 usando Snippet
  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  onMount(() => {
    initTheme();
  });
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
      <a href="/acompanhamento" class:active={page.url.pathname.startsWith("/acompanhamento")}>
        Acompanhamento
      </a>
    </nav>
    <strong class="topbar-title">
      {page.url.pathname.startsWith("/acompanhamento") ? "Acompanhamento" : "Kanban"}
    </strong>
    <div class="profile-area">
      <ThemeToggle />
      <span class="notifications" aria-label="4 notificações">♧<b>4</b></span>
      <form method="POST" action="/logout">
        <button type="submit" class="avatar" aria-label="Sair da conta" title="Sair">L</button>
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
    background: var(--topbar-bg);
    color: var(--topbar-fg);
    border-bottom: 1px solid var(--topbar-border);
  }

  .logo {
    color: var(--topbar-fg);
    font-family: var(--app-font-display);
    font-weight: 800;
    text-decoration: none;
  }

  .primary-nav {
    position: absolute;
    left: 9.5rem;
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }

  .primary-nav a {
    border-radius: 0.55rem;
    padding: 0.4rem 0.65rem;
    color: var(--topbar-link);
    font-size: 0.78rem;
    font-weight: 700;
    text-decoration: none;
  }

  .primary-nav a:hover,
  .primary-nav a.active {
    background: var(--topbar-link-hover-bg);
    color: var(--topbar-link-active);
  }

  .topbar-title {
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
    color: var(--topbar-fg);
    font-family: var(--app-font-display);
    font-size: 0.95rem;
  }

  .profile-area {
    display: flex;
    align-items: center;
    gap: 0.65rem;
  }

  .notifications {
    position: relative;
    display: grid;
    width: 2.45rem;
    height: 2.45rem;
    place-items: center;
    border: 1px solid var(--border-strong);
    border-radius: 50%;
    color: var(--text-muted);
    font-size: 1rem;
  }

  .notifications b {
    position: absolute;
    top: -0.3rem;
    right: -0.18rem;
    display: grid;
    width: 1.2rem;
    height: 1.2rem;
    place-items: center;
    border-radius: 50%;
    background: var(--brand);
    color: var(--brand-fg);
    font-size: 0.63rem;
  }

  @media (max-width: 900px) {
    .topbar-title {
      display: none;
    }
    .primary-nav {
      position: static;
      margin-left: auto;
      margin-right: 1rem;
    }
  }

  @media (max-width: 620px) {
    .primary-nav a:first-child {
      display: none;
    }
    .topbar {
      padding-inline: 1rem;
    }
  }

  .avatar {
    display: grid;
    width: 2.5rem;
    height: 2.5rem;
    place-items: center;
    border: 0;
    border-radius: 50%;
    background: var(--brand);
    color: var(--brand-fg);
    cursor: pointer;
    font: 800 0.9rem var(--app-font-display);
  }
</style>
