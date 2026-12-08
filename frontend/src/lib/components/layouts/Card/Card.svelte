<script lang="ts">
  import type { Snippet } from "svelte";
  import type { HTMLAttributes } from "svelte/elements";

  type CardProps = HTMLAttributes<HTMLDivElement> & {
    children: Snippet;
    class?: string;
  };

  let { children, class: className = "", ...restProps }: CardProps = $props();
</script>

<div
  class="w-full max-w-md rounded-2xl border border-border bg-card/90 p-6 shadow-card backdrop-blur-md sm:p-8 {className}"
  {...restProps}
>
  {@render children()}
</div>
