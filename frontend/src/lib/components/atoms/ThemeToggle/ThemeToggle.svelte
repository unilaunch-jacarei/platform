<script lang="ts">
  import { onMount } from "svelte";
  import { getTheme, setTheme, type Theme } from "#lib/theme.ts";

  type ThemeToggleProps = {
    /** Variante visual: `pill` (topbar/rodapé do rail) ou `icon` (compacta). */
    variant?: "pill" | "icon";
    class?: string;
  };

  let { variant = "pill", class: className = "" }: ThemeToggleProps = $props();

  // O tema inicial é conhecido apenas no cliente (localStorage). Evita
  // hydration mismatch renderizando o rótulo padrão até montar.
  let theme = $state<Theme>("dark");

  onMount(() => {
    theme = getTheme();
  });

  function toggle() {
    theme = setTheme(theme === "dark" ? "light" : "dark");
  }

  let label = $derived(theme === "dark" ? "Ativar modo claro" : "Ativar modo escuro");
  let current = $derived(theme === "dark" ? "Escuro" : "Claro");
</script>

<button
  type="button"
  class="theme-toggle {variant} {className}"
  aria-label={label}
  aria-pressed={theme === "light"}
  title={label}
  data-theme={theme}
  onclick={toggle}
>
  <span class="icon" aria-hidden="true">
    {#if theme === "dark"}
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
      </svg>
    {:else}
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
      </svg>
    {/if}
  </span>
  {#if variant === "pill"}
    <span class="text">{current}</span>
  {/if}
</button>

<style>
  .theme-toggle {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    min-height: 2.25rem;
    border: 1px solid var(--border);
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 0.65rem;
    background: var(--surface-card);
    color: var(--text-body);
    font: 700 0.74rem var(--app-font-display);
    cursor: pointer;
    transition:
      background 0.15s,
      border-color 0.15s,
      color 0.15s;
  }

  .theme-toggle:hover {
    background: var(--surface-hover);
    border-color: var(--border-strong);
    color: var(--text-strong);
  }

  .theme-toggle:focus-visible {
    outline: none;
    border-color: var(--border-focus);
    box-shadow: var(--focus-ring);
  }

  .theme-toggle.icon {
    min-width: 2.25rem;
    padding: 0.45rem;
  }

  .icon {
    display: grid;
    place-items: center;
    color: var(--brand-strong);
    line-height: 0;
  }

  .text {
    color: inherit;
  }
</style>
