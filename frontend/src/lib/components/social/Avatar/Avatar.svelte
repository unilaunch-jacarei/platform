<script lang="ts">
  import { avatarTone, initials } from "#lib/palette.ts";

  type AvatarSize = "xs" | "sm" | "md" | "lg" | "xl";

  type AvatarProps = {
    name: string;
    size?: AvatarSize;
    /** Presença opcional exibida na borda do avatar. */
    presence?: "online" | "focused" | "invisible" | "offline" | null;
    /**
     * Quando o nome já está visível ao lado do avatar, marque como decorativo
     * para não duplicar o texto para leitores de tela.
     */
    decorative?: boolean;
    class?: string;
  };

  let {
    name,
    size = "md",
    presence = null,
    decorative = false,
    class: className = ""
  }: AvatarProps = $props();

  let tone = $derived(avatarTone(name));

  const presenceLabel: Record<string, string> = {
    online: "Online",
    focused: "Focado",
    invisible: "Invisível",
    offline: "Offline"
  };
</script>

<span
  class="avatar {size} {className}"
  style:--avatar-bg={tone.bgVar}
  style:--avatar-fg={tone.fgVar}
  title={decorative ? undefined : name}
  aria-hidden={decorative && !presence ? "true" : undefined}
>
  <span class="initials" aria-hidden="true">{initials(name)}</span>
  {#if !decorative}
    <span class="sr-only">{name}</span>
  {/if}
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
    background: var(--avatar-bg, var(--brand-soft));
    color: var(--avatar-fg, var(--brand-strong));
    font-family: var(--app-font-display);
    font-weight: 700;
    line-height: 1;
    flex: 0 0 auto;
    user-select: none;
  }

  .avatar.xs {
    width: 1.5rem;
    height: 1.5rem;
    font-size: 0.625rem;
  }

  .avatar.sm {
    width: 2rem;
    height: 2rem;
    font-size: 0.72rem;
  }

  .avatar.md {
    width: 2.5rem;
    height: 2.5rem;
    font-size: 0.85rem;
  }

  .avatar.lg {
    width: 3.25rem;
    height: 3.25rem;
    font-size: 1.05rem;
  }

  .avatar.xl {
    width: 4.5rem;
    height: 4.5rem;
    font-size: 1.4rem;
  }

  .presence-dot {
    position: absolute;
    right: -0.1rem;
    bottom: -0.1rem;
    width: 0.72rem;
    height: 0.72rem;
    box-sizing: border-box;
    border-radius: 50%;
    border: 2px solid var(--surface-card);
  }

  .avatar.xs .presence-dot,
  .avatar.sm .presence-dot {
    width: 0.62rem;
    height: 0.62rem;
  }

  .avatar.xl .presence-dot {
    width: 0.95rem;
    height: 0.95rem;
    border-width: 2.5px;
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
