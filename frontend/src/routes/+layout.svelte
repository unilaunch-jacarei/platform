<script lang="ts">
  import type { Snippet } from "svelte";
  import Navegacao from "#lib/components/layouts/Navegacao/Navegacao.svelte";
  import favicon from "#lib/assets/favicon.svg";
  import type { LayoutData } from "./$types";
  import "@unilaunch/ui/styles/themes.css";
  import "@unilaunch/ui/styles/typography.css";
  import "@unilaunch/ui/styles/radius.css";
  import "@unilaunch/ui/styles/shadow.css";
  import "#lib/styles/globals.css";

  // Tipagem recomendada no Svelte 5 usando Snippet
  let { children, data }: { children: Snippet; data: LayoutData } = $props();
  $effect(() => {
    document.documentElement.classList.toggle("light", data.temaClaro);
    document.documentElement.classList.toggle("dark", !data.temaClaro);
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

{#if data.user}
  <Navegacao usuario={data.user} />
{/if}

{@render children()}
