<script lang="ts">
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head><title>Meus projetos | UniLaunch</title></svelte:head>

<header class="mb-8">
	<h1 class="text-2xl font-bold">Meus projetos</h1>
	<p class="mt-2 text-sm text-muted-foreground">Selecione um projeto para abrir seu quadro de tarefas.</p>
</header>

{#if !data.projetos}
	<p class="rounded-2xl border border-border bg-card p-5" role="alert">
		Não foi possível carregar os projetos. <a href="/projetos" data-sveltekit-reload>Tentar novamente</a>
	</p>
{:else if data.projetos.length === 0}
	<p class="rounded-2xl border border-border bg-card p-5">Você ainda não participa de nenhum projeto.</p>
{:else}
	<ul class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
		{#each data.projetos as projeto (projeto.id)}
			<li>
				<a class="projeto" href={'/projetos/' + encodeURIComponent(projeto.id)}>
					<div class="flex items-center gap-3">
						<svg class="icone" viewBox="0 0 24 24" fill="none" stroke="currentColor"
							stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
							<path d="M3 7h5l2 2h11v10H3z" />
						</svg>
						<h2 class="min-w-0 break-words font-display font-semibold">{projeto.titulo}</h2>
					</div>
					{#if projeto.descricao}<p class="line-clamp-2 text-sm text-muted-foreground">{projeto.descricao}</p>{/if}
					<div class="mt-auto">
						<div class="mb-1.5 flex justify-between gap-2 text-xs">
							<span class="text-muted-foreground">{projeto.tarefas} {projeto.tarefas === 1 ? 'tarefa' : 'tarefas'}</span>
							<strong>{projeto.progresso}%</strong>
						</div>
						<progress aria-label="Progresso do projeto" max="100" value={projeto.progresso}></progress>
					</div>
					<span class="flex justify-between gap-2 text-sm font-semibold">
						Abrir quadro <span aria-hidden="true">›</span>
					</span>
				</a>
			</li>
		{/each}
	</ul>
{/if}

<style>
	.projeto {
		display: flex;
		flex-direction: column;
		gap: 1rem;
		height: 100%;
		padding: 1.25rem;
		border: 1px solid var(--border);
		border-radius: 1rem;
		background: var(--card);
		color: var(--foreground);
		text-decoration: none;
	}

	.projeto:hover { border-color: var(--primary); box-shadow: var(--app-shadow-card-hover); }

	.icone {
		flex-shrink: 0;
		width: 2.75rem;
		height: 2.75rem;
		padding: .625rem;
		border: 1px solid var(--border);
		border-radius: .75rem;
		background: var(--secondary);
		color: var(--primary);
	}

	strong { color: var(--primary); }

	progress {
		display: block;
		width: 100%;
		height: .375rem;
		appearance: none;
		overflow: hidden;
		border: 0;
		border-radius: 1rem;
		background: var(--secondary);
	}

	progress::-webkit-progress-bar { background: var(--secondary); }
	progress::-webkit-progress-value { background: linear-gradient(90deg, var(--primary), var(--accent)); }
	progress::-moz-progress-bar { background: linear-gradient(90deg, var(--primary), var(--accent)); }
</style>
