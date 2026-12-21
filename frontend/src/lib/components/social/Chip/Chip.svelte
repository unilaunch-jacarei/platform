<script lang="ts">
  import type { Snippet } from "svelte";
  import type { HTMLAttributes } from "svelte/elements";

  export type ChipTone =
    | "neutral"
    | "brand"
    | "success"
    | "warning"
    | "danger"
    | "info";

  type ChipProps = HTMLAttributes<HTMLSpanElement> & {
    tone?: ChipTone;
    class?: string;
    children?: Snippet;
  };

  let { tone = "neutral", class: className = "", children, ...rest }: ChipProps = $props();
</script>

<span class="chip {tone} {className}" {...rest}>
  {@render children?.()}
</span>

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    border: 1px solid transparent;
    border-radius: 999px;
    padding: 0.18rem 0.55rem;
    font: 700 0.68rem var(--app-font-display);
    line-height: 1.4;
    white-space: nowrap;
  }

  .chip.neutral {
    background: var(--surface-soft);
    color: var(--text-muted);
    border-color: var(--border-subtle);
  }

  .chip.brand {
    background: var(--brand-soft);
    color: var(--brand-strong);
    border-color: color-mix(in srgb, var(--brand) 30%, transparent);
  }

  .chip.success {
    background: var(--state-success-soft);
    color: var(--state-success);
  }

  .chip.warning {
    background: var(--state-warning-soft);
    color: var(--state-warning);
  }

  .chip.danger {
    background: var(--state-danger-soft);
    color: var(--state-danger);
  }

  .chip.info {
    background: var(--state-info-soft);
    color: var(--state-info);
  }
</style>
