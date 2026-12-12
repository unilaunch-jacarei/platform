<script lang="ts">
  import type { Snippet } from "svelte";
  import { page } from "$app/state";
  import favicon from "#lib/assets/favicon.svg";
  import type { LayoutData } from "./$types";
  import "@unilaunch/ui/styles/themes.css";
  import "@unilaunch/ui/styles/typography.css";
  import "@unilaunch/ui/styles/radius.css";
  import "@unilaunch/ui/styles/shadow.css";
  import "#lib/styles/globals.css";

  // Tipagem recomendada no Svelte 5 usando Snippet
  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  type NavItem = { href: string; label: string; exact?: boolean };
  const NAV_ITEMS: readonly NavItem[] = [
    { href: "/", label: "Kanban", exact: true },
    { href: "/dashboard", label: "Dashboard" },
    { href: "/acompanhamento", label: "Acompanhamento" },
    { href: "/conquistas", label: "Conquistas" },
    { href: "/comunidade", label: "Comunidade" }
  ];

  function isActive(item: NavItem, pathname: string): boolean {
    return item.exact ? pathname === item.href : pathname.startsWith(item.href);
  }

  let topbarTitle = $derived(
    NAV_ITEMS.find((item) => isActive(item, page.url.pathname))?.label ?? "Kanban"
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
      {#each NAV_ITEMS as item (item.href)}
        <a href={item.href} class:active={isActive(item, page.url.pathname)}>{item.label}</a>
      {/each}
    </nav>
    <strong class="topbar-title">{topbarTitle}</strong>
    <div class="profile-area">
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
    position: absolute;
    left: 9.5rem;
    display: flex;
    align-items: center;
    gap: 0.4rem;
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
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
    color: #f2f3fb;
    font-family: var(--app-font-display);
    font-size: 0.95rem;
  }

  .profile-area { display: flex; align-items: center; gap: 0.65rem; }
  @media (max-width: 900px) {
    .topbar-title { display: none; }
    .primary-nav { position: static; margin-left: auto; margin-right: 1rem; }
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
    cursor: pointer;
    font: 800 .9rem var(--app-font-display);
  }
</style>
