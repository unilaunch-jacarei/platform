<script lang="ts">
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
  {@render children()}
</main>

<style>
  .fluido {
    isolation: isolate;
    min-height: 100svh;
    overflow: clip;
  }
  .fluido::before {
    content: "";
    position: absolute;
    inset: -12%;
    z-index: -1;
    pointer-events: none;
    background:
      radial-gradient(ellipse at 22% 55%, rgb(82 39 255 / 37%), transparent 43%),
      radial-gradient(ellipse at 72% 60%, rgb(255 159 252 / 22%), transparent 40%),
      radial-gradient(ellipse at 52% 26%, rgb(180 151 207 / 22%), transparent 40%),
      radial-gradient(ellipse at 65% 88%, rgb(82 39 255 / 24%), transparent 40%);
    filter: blur(2rem);
  }
  @media (prefers-reduced-motion: no-preference) {
    .fluido::before { animation: corrente 14s ease-in-out infinite alternate; }
    @keyframes corrente { to { transform: translate(5%, -4%) rotate(8deg) scale(1.12); } }
  }
</style>
