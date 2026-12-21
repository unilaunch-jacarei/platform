<script lang="ts">
  import type { Snippet } from "svelte";
  import type { HTMLAttributes } from "svelte/elements";

  export type ChipTone =
    | "neutral"
    | "brand"
    | "social"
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
    padding: 0.2rem 0.6rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    line-height: 1.35;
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

  .chip.social {
    background: var(--social-accent-soft);
    color: var(--social-accent);
    border-color: color-mix(in srgb, var(--social-accent) 28%, transparent);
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
