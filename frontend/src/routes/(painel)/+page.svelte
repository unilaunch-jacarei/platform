<script lang="ts">
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
	let indicadores = $derived.by(() => {
		const projetos = data.projetos ?? [];
		return [
			{ nome: 'Projetos', valor: projetos.length },
			{ nome: 'Tarefas', valor: projetos.reduce((total, projeto) => total + projeto.tarefas, 0) },
			{ nome: 'Tarefas finalizadas', valor: projetos.reduce((total, projeto) => total + projeto.finalizadas, 0) },
			{ nome: 'Progresso médio', valor: projetos.length ? `${Math.round(projetos.reduce((total, projeto) => total + projeto.progresso, 0) / projetos.length)}%` : '—' }
		];
	});
</script>

<svelte:head><title>Visão geral | UniLaunch</title></svelte:head>
<h1 class="text-3xl font-bold">{data.user?.nome ? `Olá, ${data.user.nome}!` : 'Boas-vindas!'}</h1>
<p class="mb-6 text-muted-foreground">Veja um resumo dos seus projetos.</p>
{#if data.projetos}
	<dl class="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
		{#each indicadores as indicador (indicador.nome)}
			<div class="rounded-2xl border border-border bg-card p-5">
				<dt class="text-sm text-muted-foreground">{indicador.nome}</dt>
				<dd class="mt-2 text-3xl font-bold">{indicador.valor}</dd>
			</div>
		{/each}
	</dl>
{:else}
	<p role="alert">Não foi possível carregar o resumo dos projetos.</p>
{/if}
<section class="rounded-2xl border border-border bg-card p-5">
	<h2 class="mb-3 text-xl font-bold">Acesso rápido</h2>
	<div class="flex flex-wrap gap-5 font-semibold">
		<a href="/projetos">Ver meus projetos →</a>
		<a href="/conquistas">Minhas conquistas →</a>
		<a href="/acompanhamento">Acompanhamento →</a>
	</div>
</section>
