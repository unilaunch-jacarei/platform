<script lang="ts">
  type IconProps = {
    class?: string;
  };

  let { class: className = "size-5" }: IconProps = $props();
</script>

<svg
  class={className}
  fill="none"
  stroke="currentColor"
  viewBox="0 0 24 24"
  stroke-width="1.75"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
>
  <path d="M10.27 21a2 2 0 0 0 3.46 0" />
  <path d="M3.26 15.33A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.67C19.41 13.86 18 12.5 18 8A6 6 0 0 0 6 8c0 4.5-1.41 5.86-2.74 7.33" />
</svg>
