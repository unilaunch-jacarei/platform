<script lang="ts">
  import type { Snippet } from "svelte";

  type CenteredLayoutProps = {
    children: Snippet;
    fundoFluido?: boolean;
    showBrandHeader?: boolean;
    class?: string;
  };

  let {
    children,
    fundoFluido = false,
    showBrandHeader = true,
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
  .fluido { isolation: isolate; overflow: hidden; }
  .fluido::before {
    content: "";
    position: absolute;
    inset: -10%;
    z-index: -1;
    pointer-events: none;
    background:
      radial-gradient(ellipse at 18% 28%, rgb(82 39 255 / 30%), transparent 42%),
      radial-gradient(ellipse at 78% 68%, rgb(255 159 252 / 18%), transparent 38%),
      radial-gradient(ellipse at 40% 90%, rgb(180 151 207 / 16%), transparent 40%);
  }
  @media (prefers-reduced-motion: no-preference) {
    .fluido::before { animation: corrente 16s ease-in-out infinite alternate; }
    @keyframes corrente { to { transform: translate(5%, -4%) scale(1.08); } }
  }
</style>
