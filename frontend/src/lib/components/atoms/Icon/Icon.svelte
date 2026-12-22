<script lang="ts" module>
  export type IconName =
    | "home"
    | "compass"
    | "briefcase"
    | "user"
    | "folder"
    | "board"
    | "chart"
    | "clock"
    | "laptop"
    | "plus"
    | "x"
    | "check"
    | "trash"
    | "edit"
    | "search"
    | "filter"
    | "send"
    | "arrow-left"
    | "arrow-right"
    | "external"
    | "chevron-down"
    | "chevron-right"
    | "sun"
    | "moon"
    | "logout"
    | "shield"
    | "users"
    | "award"
    | "menu"
    | "more"
    | "dot"
    | "flame"
    | "alert"
    | "info"
    | "calendar"
    | "flag"
    | "link"
    | "eye"
    | "eye-off"
    | "inbox"
    | "sparkles"
    | "circle-check"
    | "store"
    | "heart"
    | "heart-filled"
    | "bookmark"
    | "bookmark-filled"
    | "message"
    | "share"
    | "pin"
    | "lock"
    | "coins"
    | "crown"
    | "star"
    | "repeat";
</script>

<script lang="ts">
  type IconProps = {
    name: IconName;
    size?: number | string;
    strokeWidth?: number;
    class?: string;
  };

  let {
    name,
    size = 18,
    strokeWidth = 1.75,
    class: className = ""
  }: IconProps = $props();

  let dimension = $derived(typeof size === "number" ? `${size}px` : size);
</script>

<svg
  class="ul-icon {className}"
  width={dimension}
  height={dimension}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width={strokeWidth}
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
  focusable="false"
>
  {#if name === "home"}
    <path d="M3 10.5 12 3l9 7.5" />
    <path d="M5 9.5V20a1 1 0 0 0 1 1h4.5v-6h3v6H18a1 1 0 0 0 1-1V9.5" />
  {:else if name === "compass"}
    <circle cx="12" cy="12" r="9" />
    <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" />
  {:else if name === "briefcase"}
    <rect x="3" y="7" width="18" height="13" rx="2" />
    <path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    <path d="M3 12.5h18" />
  {:else if name === "user"}
    <circle cx="12" cy="8" r="4" />
    <path d="M4.5 20a7.5 7.5 0 0 1 15 0" />
  {:else if name === "folder"}
    <path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z" />
  {:else if name === "board"}
    <rect x="3" y="4" width="5" height="14" rx="1.2" />
    <rect x="9.5" y="4" width="5" height="9" rx="1.2" />
    <rect x="16" y="4" width="5" height="16" rx="1.2" />
  {:else if name === "chart"}
    <path d="M4 19h16" />
    <path d="M7 15v-4" />
    <path d="M12 15V7" />
    <path d="M17 15v-6" />
  {:else if name === "clock"}
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3.5 2" />
  {:else if name === "laptop"}
    <rect x="4" y="5" width="16" height="11" rx="1.5" />
    <path d="M2 19h20" />
  {:else if name === "plus"}
    <path d="M12 5v14" />
    <path d="M5 12h14" />
  {:else if name === "x"}
    <path d="M18 6 6 18" />
    <path d="m6 6 12 12" />
  {:else if name === "check"}
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  {:else if name === "trash"}
    <path d="M3 6h18" />
    <path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" />
    <path d="M19 6l-1 14a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1L5 6" />
    <path d="M10 11v6" />
    <path d="M14 11v6" />
  {:else if name === "edit"}
    <path d="M12 20h9" />
    <path d="M16.5 3.5a2.12 2.12 0 1 1 3 3L7 19l-4 1 1-4Z" />
  {:else if name === "search"}
    <circle cx="11" cy="11" r="7" />
    <path d="m20 20-3.8-3.8" />
  {:else if name === "filter"}
    <path d="M3 5h18l-7 8v6l-4-2v-4L3 5Z" />
  {:else if name === "send"}
    <path d="M22 2 11 13" />
    <path d="m22 2-7 20-4-9-9-4Z" />
  {:else if name === "arrow-left"}
    <path d="M19 12H5" />
    <path d="m11 6-6 6 6 6" />
  {:else if name === "arrow-right"}
    <path d="M5 12h14" />
    <path d="m13 6 6 6-6 6" />
  {:else if name === "external"}
    <path d="M15 3h6v6" />
    <path d="M10 14 21 3" />
    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
  {:else if name === "chevron-down"}
    <path d="m6 9 6 6 6-6" />
  {:else if name === "chevron-right"}
    <path d="m9 6 6 6-6 6" />
  {:else if name === "sun"}
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
  {:else if name === "moon"}
    <path d="M20.5 14.5A8.5 8.5 0 1 1 9.5 3.5a6.8 6.8 0 0 0 11 11Z" />
  {:else if name === "logout"}
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <path d="m16 17 5-5-5-5" />
    <path d="M21 12H9" />
  {:else if name === "shield"}
    <path d="M12 3 4.5 6v6c0 4.8 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.7 7.5-9.5V6L12 3Z" />
    <path d="m9 12 2 2 4-4" />
  {:else if name === "users"}
    <circle cx="9" cy="8" r="3.5" />
    <path d="M2.5 19a6.5 6.5 0 0 1 13 0" />
    <circle cx="17" cy="9" r="2.8" />
    <path d="M18.2 14.2a5.5 5.5 0 0 1 3.3 4.8" />
  {:else if name === "award"}
    <circle cx="12" cy="9" r="5.5" />
    <path d="M8.8 13.7 7.5 21l4.5-2.4L16.5 21l-1.3-7.3" />
  {:else if name === "menu"}
    <path d="M4 6h16" />
    <path d="M4 12h16" />
    <path d="M4 18h16" />
  {:else if name === "more"}
    <circle cx="5" cy="12" r="1.2" fill="currentColor" stroke="none" />
    <circle cx="12" cy="12" r="1.2" fill="currentColor" stroke="none" />
    <circle cx="19" cy="12" r="1.2" fill="currentColor" stroke="none" />
  {:else if name === "dot"}
    <circle cx="12" cy="12" r="4" fill="currentColor" stroke="none" />
  {:else if name === "flame"}
    <path d="M12 2.5c1.5 3 4.5 4.8 4.5 9.2A4.5 4.5 0 1 1 7.5 12c0-2.1 1-3.8 2.2-5 0 2 1.1 2.8 1.8 3 0-2.7-.2-5.1.5-7.5Z" />
  {:else if name === "alert"}
    <path d="m10.3 3.9-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3l-8-14a2 2 0 0 0-3.4 0Z" />
    <path d="M12 9v4" />
    <path d="M12 17h.01" />
  {:else if name === "info"}
    <circle cx="12" cy="12" r="9" />
    <path d="M12 16v-4" />
    <path d="M12 8h.01" />
  {:else if name === "calendar"}
    <rect x="3" y="5" width="18" height="16" rx="2" />
    <path d="M16 3v4M8 3v4M3 10h18" />
  {:else if name === "flag"}
    <path d="M5 21V4" />
    <path d="M5 4h11l-2 4.5L16 13H5" />
  {:else if name === "link"}
    <path d="M10 13a5 5 0 0 0 7.07 0l2.83-2.83a5 5 0 0 0-7.07-7.07L11.2 4.7" />
    <path d="M14 11a5 5 0 0 0-7.07 0L4.1 13.83a5 5 0 1 0 7.07 7.07l1.63-1.6" />
  {:else if name === "eye"}
    <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" />
    <circle cx="12" cy="12" r="3" />
  {:else if name === "eye-off"}
    <path d="M9.9 4.2A10.7 10.7 0 0 1 12 4c6.5 0 10 8 10 8a17.5 17.5 0 0 1-2.2 3.3" />
    <path d="M6.6 6.6A17.8 17.8 0 0 0 2 12s3.5 8 10 8a10 10 0 0 0 5.4-1.6" />
    <path d="M14.1 14.1a3 3 0 0 1-4.2-4.2" />
    <path d="M2 2l20 20" />
  {:else if name === "inbox"}
    <path d="M4 13h4l2 3h4l2-3h4" />
    <path d="M5.5 5h13a1.5 1.5 0 0 1 1.4 1l2 7v5a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-5l2-7a1.5 1.5 0 0 1 1.5-1Z" />
  {:else if name === "sparkles"}
    <path d="m12 3 1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8L12 3Z" />
    <path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" />
  {:else if name === "circle-check"}
    <circle cx="12" cy="12" r="9" />
    <path d="m8.5 12.5 2.4 2.4 4.6-5" />
  {:else if name === "store"}
    <path d="M4 7.5 5.5 4h13L20 7.5" />
    <path d="M3 7.5h18v1.5a3 3 0 0 1-3 3 3 3 0 0 1-3-3 3 3 0 0 1-3 3 3 3 0 0 1-3-3 3 3 0 0 1-3 3 3 3 0 0 1-3-3V7.5Z" />
    <path d="M5 12v7a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-7" />
    <path d="M9.5 20v-4.5h5V20" />
  {:else if name === "heart"}
    <path d="M12 20.3c-.4 0-.8-.1-1.1-.4C6.6 16.3 3 13 3 8.9A4.9 4.9 0 0 1 7.9 4c1.6 0 3.1.8 4.1 2.1A5.2 5.2 0 0 1 16.1 4 4.9 4.9 0 0 1 21 8.9c0 4.1-3.6 7.4-7.9 11-.3.3-.7.4-1.1.4Z" />
  {:else if name === "heart-filled"}
    <path
      d="M12 20.3c-.4 0-.8-.1-1.1-.4C6.6 16.3 3 13 3 8.9A4.9 4.9 0 0 1 7.9 4c1.6 0 3.1.8 4.1 2.1A5.2 5.2 0 0 1 16.1 4 4.9 4.9 0 0 1 21 8.9c0 4.1-3.6 7.4-7.9 11-.3.3-.7.4-1.1.4Z"
      fill="currentColor"
      stroke="none"
    />
  {:else if name === "bookmark"}
    <path d="M6 4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21l-6-4-6 4V4.5Z" />
  {:else if name === "bookmark-filled"}
    <path
      d="M6 4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21l-6-4-6 4V4.5Z"
      fill="currentColor"
      stroke="none"
    />
  {:else if name === "message"}
    <path d="M5 18.5 3.5 21V6a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H7l-2 1.5Z" />
  {:else if name === "share"}
    <circle cx="18" cy="5.5" r="2.5" />
    <circle cx="6" cy="12" r="2.5" />
    <circle cx="18" cy="18.5" r="2.5" />
    <path d="m8.2 13.3 7.6 3.9" />
    <path d="m15.8 6.8-7.6 3.9" />
  {:else if name === "pin"}
    <path d="M15 4v5l2.5 2.5V13h-11v-1.5L9 9V4" />
    <path d="M8 4h8" />
    <path d="M12 13v7" />
  {:else if name === "lock"}
    <rect x="5" y="10.5" width="14" height="10" rx="2" />
    <path d="M8 10.5V7.5a4 4 0 0 1 8 0v3" />
  {:else if name === "coins"}
    <circle cx="9.5" cy="9.5" r="5.5" />
    <path d="M14.7 10.6a5.5 5.5 0 1 1-4.1 4.1" />
    <path d="M9.5 7.2v4.6" />
  {:else if name === "crown"}
    <path d="M3 18h18" />
    <path d="m4 15 1.5-8.5L10 11l2-5 2 5 4.5-4.5L20 15H4Z" />
  {:else if name === "star"}
    <path d="m12 3.5 2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.3-4.1 5.9-.9L12 3.5Z" />
  {:else if name === "repeat"}
    <path d="m17 3 3 3-3 3" />
    <path d="M4 11V9a3 3 0 0 1 3-3h13" />
    <path d="m7 21-3-3 3-3" />
    <path d="M20 13v2a3 3 0 0 1-3 3H4" />
  {/if}
</svg>

<style>
  .ul-icon {
    display: inline-block;
    flex: 0 0 auto;
    vertical-align: middle;
  }
</style>
