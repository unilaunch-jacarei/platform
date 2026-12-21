<script lang="ts">
  type AvatarSize = "sm" | "md" | "lg";

  type AvatarProps = {
    name: string;
    size?: AvatarSize;
    /** Presença opcional exibida na borda do avatar. */
    presence?: "online" | "focused" | "invisible" | "offline" | null;
    class?: string;
  };

  let { name, size = "md", presence = null, class: className = "" }: AvatarProps = $props();

  function initials(value: string) {
    const parts = value.trim().split(/\s+/).filter(Boolean);
    if (parts.length === 0) return "?";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  const presenceLabel: Record<string, string> = {
    online: "Online",
    focused: "Focado",
    invisible: "Invisível",
    offline: "Offline"
  };
</script>

<span class="avatar {size} {className}" title={name}>
  <span class="initials" aria-hidden="true">{initials(name)}</span>
  <span class="sr-only">{name}</span>
  {#if presence}
    <span
      class="presence-dot {presence}"
      role="img"
      aria-label={`Presença: ${presenceLabel[presence]}`}
      title={presenceLabel[presence]}
    ></span>
  {/if}
</span>

<style>
  .avatar {
    position: relative;
    display: inline-grid;
    place-items: center;
    border-radius: 50%;
    background: var(--brand-soft);
    color: var(--brand-strong);
    font-family: var(--app-font-display);
    font-weight: 800;
    line-height: 1;
    flex: 0 0 auto;
  }

  .avatar.sm {
    width: 1.9rem;
    height: 1.9rem;
    font-size: 0.66rem;
  }

  .avatar.md {
    width: 2.5rem;
    height: 2.5rem;
    font-size: 0.8rem;
  }

  .avatar.lg {
    width: 3.25rem;
    height: 3.25rem;
    font-size: 1rem;
  }

  .presence-dot {
    position: absolute;
    right: -0.1rem;
    bottom: -0.1rem;
    width: 0.72rem;
    height: 0.72rem;
    box-sizing: border-box;
    border-radius: 50%;
    border: 2px solid var(--card);
  }

  .presence-dot.online {
    background: var(--presence-online);
  }
  .presence-dot.focused {
    background: var(--presence-focused);
  }
  .presence-dot.invisible {
    background: var(--presence-invisible);
  }
  .presence-dot.offline {
    background: var(--presence-offline);
  }
</style>
