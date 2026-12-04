<script lang="ts">
  import brandIcon from "../../../assets/unilaunch-app-icon.svg";

  type BrandIconProps = {
    size?: "sm" | "md" | "lg";
    class?: string;
  };

  let { size = "md", class: className = "" }: BrandIconProps = $props();
</script>

<img class="brand-icon {size} {className}" src={brandIcon} alt="" />

<style>
  .brand-icon {
    display: inline-block;
    flex-shrink: 0;
    width: var(--size);
    height: var(--size);
    border-radius: 1rem;
    box-shadow: 0 0 25px color-mix(in srgb, var(--primary) 45%, transparent);
    transition: transform 300ms;
  }

  .brand-icon:hover {
    transform: scale(1.05);
  }

  .sm {
    --size: 2.5rem;
    border-radius: 0.75rem;
  }

  .md {
    --size: 3.5rem;
  }

  .lg {
    --size: 4rem;
  }
</style>
