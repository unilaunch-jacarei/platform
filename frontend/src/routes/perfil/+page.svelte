<script lang="ts">
	import type { PageProps } from './$types';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	let { data }: PageProps = $props();
</script>

<svelte:head><title>Meu perfil | UniLaunch</title></svelte:head>
<main class="mx-auto max-w-4xl px-4 py-8 sm:px-6">
	<h1 class="mb-6 text-2xl font-bold">Meu perfil</h1>
	{#if data.user}
		<section class="perfil rounded-2xl border border-border" aria-labelledby="nome-perfil">
			<div class="capa" aria-hidden="true"></div>
			<div class="px-5 pb-6 sm:px-8">
				<span aria-hidden="true" class="avatar">{authorInitial(data.user)}</span>
				<h2 id="nome-perfil" class="mt-4 break-words text-xl font-bold">{authorDisplayName(data.user)}</h2>
				<p class="mb-5 break-words text-sm text-muted-foreground">{data.user.email}</p>
				<a class="font-semibold" href="/conquistas">Ver minhas conquistas <span aria-hidden="true">›</span></a>
			</div>
		</section>
	{/if}
</main>

<style>
	.perfil { overflow: hidden; background: var(--profile-shell-bg); }

	.capa {
		height: clamp(7rem, 20vw, 11rem);
		background: var(--profile-cover-glow), var(--profile-cover-bg);
	}

	.avatar {
		position: relative;
		display: grid;
		width: 4.5rem;
		height: 4.5rem;
		margin-top: -2.25rem;
		place-items: center;
		border: .25rem solid var(--profile-shell-color);
		border-radius: 50%;
		background: linear-gradient(135deg, var(--primary), var(--accent));
		color: var(--primary-foreground);
		font: 800 1.5rem var(--app-font-display);
	}
</style>
