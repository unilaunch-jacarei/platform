<script lang="ts">
	import type { LayoutProps } from './$types';
	let { children }: LayoutProps = $props();
</script>

<main class="relative isolate min-h-[calc(100svh-4rem)] mx-auto max-w-7xl px-4 py-8 sm:px-6">
	{@render children()}
</main>
