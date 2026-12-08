<script lang="ts">
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
</script>

<svelte:head><title>Meus projetos | UniLaunch</title></svelte:head>
<h1 class="text-3xl font-bold">Meus projetos</h1>
<p class="mb-6 text-muted-foreground">Selecione um projeto para abrir seu quadro de tarefas.</p>
{#if !data.projetos}
	<p role="alert">Não foi possível carregar os projetos. <a href="/projetos" data-sveltekit-reload>Tentar novamente</a></p>
{:else}
	<div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
		{#each data.projetos as projeto (projeto.id)}
			<a class="rounded-2xl border border-border bg-card p-5 text-foreground hover:border-primary" href={'/projetos/' + encodeURIComponent(projeto.id)}>
				<h2 class="text-xl font-bold">{projeto.titulo}</h2>
				{#if projeto.descricao}<p class="mt-2 text-muted-foreground">{projeto.descricao}</p>{/if}
				<p class="mt-4 text-sm">{projeto.tarefas} tarefas · {projeto.progresso}% concluído</p>
				<progress class="w-full accent-primary" aria-label="Progresso do projeto" max="100" value={projeto.progresso}></progress>
			</a>
		{:else}
			<p>Você ainda não participa de nenhum projeto.</p>
		{/each}
	</div>
{/if}
