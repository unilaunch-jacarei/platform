<script lang="ts">
  import { onMount } from "svelte";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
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
    <Icon name={theme === "dark" ? "sun" : "moon"} size={16} strokeWidth={1.8} />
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
