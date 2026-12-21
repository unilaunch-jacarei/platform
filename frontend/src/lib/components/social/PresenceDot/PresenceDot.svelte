<script lang="ts">
  export type PresenceState = "online" | "focused" | "invisible" | "offline";

  type PresenceDotProps = {
    state: PresenceState;
    label?: string;
    class?: string;
  };

  let { state, label, class: className = "" }: PresenceDotProps = $props();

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
  <span class="label">{text}</span>
</span>

<style>
  .presence {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    font: 700 0.72rem var(--app-font-display);
    color: var(--text-muted);
  }

  .dot {
    width: 0.55rem;
    height: 0.55rem;
    border-radius: 50%;
    background: var(--presence-offline);
  }

  .online .dot {
    background: var(--presence-online);
  }
  .focused .dot {
    background: var(--presence-focused);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--presence-focused) 22%, transparent);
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
