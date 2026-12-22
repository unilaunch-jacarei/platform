<script lang="ts">
  export type PresenceState = "online" | "focused" | "invisible" | "offline";

  type PresenceDotProps = {
    state: PresenceState;
    label?: string;
    showLabel?: boolean;
    class?: string;
  };

  let {
    state,
    label,
    showLabel = true,
    class: className = ""
  }: PresenceDotProps = $props();

  const defaultLabel: Record<PresenceState, string> = {
    online: "Online",
    focused: "Focado",
    invisible: "Invisível",
    offline: "Offline"
  };

  let text = $derived(label ?? defaultLabel[state]);
</script>

<span class="presence {state} {className}" title={text}>
  <span class="dot" aria-hidden="true"></span>
  {#if showLabel}
    <span class="label">{text}</span>
  {:else}
    <span class="sr-only">{text}</span>
  {/if}
</span>

<style>
  .presence {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    color: var(--text-muted);
    line-height: 1.2;
  }

  .dot {
    width: 0.56rem;
    height: 0.56rem;
    border-radius: 50%;
    flex: 0 0 auto;
    background: var(--presence-offline);
  }

  .online .dot {
    background: var(--presence-online);
    box-shadow: 0 0 0 2px color-mix(in srgb, var(--presence-online) 20%, transparent);
  }
  .focused .dot {
    background: var(--presence-focused);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--presence-focused) 24%, transparent);
  }
  .invisible .dot {
    background: var(--presence-invisible);
  }
  .offline .dot {
    background: var(--presence-offline);
  }

  .online .label,
  .focused .label {
    color: var(--text-body);
  }
</style>
