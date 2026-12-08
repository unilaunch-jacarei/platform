<script lang="ts">
	import type { LayoutProps } from './$types';
	let { children }: LayoutProps = $props();
</script>

<main class="mx-auto max-w-6xl px-4 py-8 sm:px-6">
	{@render children()}
</main>
