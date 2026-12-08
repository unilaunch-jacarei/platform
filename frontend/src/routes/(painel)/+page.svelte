<script lang="ts">
	import FundoFluido from '#lib/components/layouts/FundoFluido/FundoFluido.svelte';
	import BadgeMedal from '#lib/components/organisms/BadgeMedal/BadgeMedal.svelte';
	import { formatHours } from '#lib/hours.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const atalhos = [
		{ nome: 'Ver meus projetos', href: '/projetos' },
		{ nome: 'Minhas conquistas', href: '/conquistas' },
		{ nome: 'Acompanhamento', href: '/acompanhamento' },
		{ nome: 'Meu perfil', href: '/perfil' }
	];
	let projetosRecentes = $derived(data.projetos?.slice(0, 3) ?? []);
	let indicadores = $derived.by(() => {
		const projetos = data.projetos ?? [];
		const tarefas = projetos.reduce((total, projeto) => total + projeto.tarefas, 0);
		const finalizadas = projetos.reduce((total, projeto) => total + projeto.finalizadas, 0);
		const progresso = projetos.reduce((total, projeto) => total + projeto.progresso, 0);
		return [
			{ nome: 'Horas trabalhadas', valor: data.segundos === null ? '—' : formatHours(data.segundos),
				cor: 'var(--primary)', icone: 'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18m0 4v5l3 2' },
			{ nome: 'Projetos', valor: projetos.length, cor: 'var(--primary)', icone: 'M3 7h5l2 2h11v10H3z' },
			{ nome: 'Tarefas', valor: tarefas, cor: 'var(--accent)', icone: 'M4 6h16M4 12h16M4 18h10' },
			{ nome: 'Tarefas finalizadas', valor: finalizadas, cor: 'var(--green)', icone: 'M5 12l4 4L19 6' },
			{ nome: 'Conquistas', valor: data.totalConquistas ?? '—', cor: 'var(--yellow)',
				icone: 'M12 3a5 5 0 1 0 0 10 5 5 0 1 0 0-10m-4 9-2 9 6-4 6 4-2-9' },
			{ nome: 'Progresso médio', valor: projetos.length ? `${Math.round(progresso / projetos.length)}%` : '—',
				cor: 'var(--cyan)', icone: 'M3 18l6-6 4 4 8-8m-5 0h5v5' }
		];
	});
</script>

<svelte:head><title>Visão geral | UniLaunch</title></svelte:head>

<FundoFluido painel />
<header class="mb-8">
	<h1 class="text-3xl font-bold">
		{#if data.user?.nome}Olá, <span class="nome">{data.user.nome}</span>!
		{:else}Boas-vindas!{/if}
	</h1>
	<p class="mt-2 text-sm text-muted-foreground">Veja um resumo dos seus projetos.</p>
</header>

{#if data.projetos}
	<dl class="mb-8 grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3 xl:grid-cols-6">
		{#each indicadores as indicador (indicador.nome)}
			<div class="indicador rounded-2xl border border-border bg-card p-4 sm:p-5" style:--cor={indicador.cor}>
				<dt class="font-medium">{indicador.nome}</dt>
				<dd class="font-display text-2xl font-bold">{indicador.valor}</dd>
				<svg class="icone" viewBox="0 0 24 24" fill="none" stroke="currentColor"
					stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
					<path d={indicador.icone} />
				</svg>
			</div>
		{/each}
	</dl>
{:else}
	<p class="mb-6 rounded-2xl border border-border bg-card p-5" role="alert">
		Não foi possível carregar o resumo dos projetos.
	</p>
{/if}

<div class="grid gap-6 lg:grid-cols-3">
	{#if projetosRecentes.length}
		<section class="rounded-2xl border border-border bg-card p-5 sm:p-6 lg:col-span-2" aria-labelledby="titulo-quadros">
			<h2 id="titulo-quadros" class="mb-4 font-display text-lg font-bold">Progresso dos projetos</h2>
			<ul class="grid gap-2">
				{#each projetosRecentes as projeto (projeto.id)}
					<li>
						<a class="atalho" href={'/projetos/' + encodeURIComponent(projeto.id)}>
							<span class="nome-projeto">{projeto.titulo}</span>
							<span class="percentual" aria-label={`${projeto.progresso}% concluído`}>{projeto.progresso}%</span>
						</a>
					</li>
				{/each}
			</ul>
		</section>
	{/if}
	<section class="rounded-2xl border border-border bg-card p-5 sm:p-6" aria-labelledby="titulo-conquistas">
		<h2 id="titulo-conquistas" class="mb-4 font-display text-lg font-bold">Suas conquistas</h2>
		{#if data.medalhas.length}
			<ul class="grid grid-cols-2 gap-3">
				{#each data.medalhas as medalha (medalha.id)}
					<li class="flex flex-col items-center gap-2 rounded-xl border border-border bg-secondary p-3 text-center">
						<BadgeMedal size="small" tier={medalha.tier} reliefSvg={medalha.relief_svg} />
						<span class="text-xs font-semibold">{medalha.name}</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="text-sm text-muted-foreground">
				{data.totalConquistas === null ? 'Não foi possível carregar as conquistas.' : 'Suas medalhas aparecerão aqui após a primeira conquista.'}
			</p>
		{/if}
	</section>
	<section class="rounded-2xl border border-border bg-card p-5 sm:p-6 lg:col-span-2" aria-labelledby="titulo-atalhos">
		<h2 id="titulo-atalhos" class="mb-4 font-display text-lg font-bold">Acesso rápido</h2>
		<ul class="grid gap-2">
			{#each atalhos as atalho (atalho.href)}
				<li>
					<a class="atalho" href={atalho.href}>
						{atalho.nome}
						<span class="seta" aria-hidden="true">›</span>
					</a>
				</li>
			{/each}
		</ul>
	</section>
</div>

<style>
	.nome { color: var(--primary); overflow-wrap: anywhere; }

	.indicador {
		display: grid;
		grid-template-areas: 'icone' 'valor' 'rotulo';
		gap: .35rem;
		background-image: radial-gradient(ellipse at top right, color-mix(in srgb, var(--cor) 12%, transparent), transparent 65%);
	}

	dt { grid-area: rotulo; font-size: .875rem; }
	dd { grid-area: valor; }

	.icone {
		grid-area: icone;
		width: 2.5rem;
		height: 2.5rem;
		margin-bottom: .5rem;
		padding: .625rem;
		border: 1px solid color-mix(in srgb, var(--cor) 26%, transparent);
		border-radius: .75rem;
		background: color-mix(in srgb, var(--cor) 14%, transparent);
		color: var(--cor);
	}

	.atalho {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: .5rem;
		min-height: 44px;
		padding: .65rem .85rem;
		border: 1px solid var(--border);
		border-radius: .75rem;
		background: var(--secondary);
		color: var(--foreground);
		font-size: .875rem;
		font-weight: 600;
		text-decoration: none;
	}

	.atalho:hover { border-color: var(--primary); }
	.nome-projeto { min-width: 0; overflow-wrap: anywhere; }
	.percentual { color: var(--accent-strong); }
	.seta { color: var(--accent-strong); font-size: 1.2rem; line-height: 1; }
</style>
