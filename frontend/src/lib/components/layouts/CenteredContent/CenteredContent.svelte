<script lang="ts">
  import FundoFluido from "../FundoFluido/FundoFluido.svelte";
  import type { Snippet } from "svelte";

  type CenteredLayoutProps = {
    children: Snippet;
    fundoFluido?: boolean;
    class?: string;
  };

  let {
    children,
    fundoFluido = false,
    class: className = "",
  }: CenteredLayoutProps = $props();
</script>

<main
  class:fluido={fundoFluido}
  class="min-h-screen w-full flex flex-col items-center justify-center p-4 bg-background relative overflow-x-clip {className}"
>
  {#if fundoFluido}<FundoFluido />{/if}
  {@render children()}
</main>

<style>
  .fluido {
    isolation: isolate;
    min-height: 100svh;
    overflow: clip;
  }
</style>
