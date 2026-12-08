<script lang="ts">
	import type { PageProps } from './$types';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	let { data }: PageProps = $props();
</script>

<svelte:head><title>Meu perfil | UniLaunch</title></svelte:head>
<main class="mx-auto max-w-3xl p-6">
	<h1 class="mb-6 text-3xl font-bold">Meu perfil</h1>
	{#if data.user}
		<section class="rounded-2xl border border-border bg-card p-6">
			<span aria-hidden="true" class="mb-4 grid size-14 place-items-center rounded-full bg-primary text-xl text-primary-foreground">{authorInitial(data.user)}</span>
			<h2 class="text-xl font-bold">{authorDisplayName(data.user)}</h2>
			<p class="mb-4 text-muted-foreground">{data.user.email}</p>
			<a href="/conquistas">Ver minhas conquistas →</a>
		</section>
	{/if}
</main>
