<script lang="ts">
	import { boardProgress, type HomeBoard } from '#lib/boards.ts';
	import { formatHours } from '#lib/hours.ts';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const horasPorQuadro = $derived(
		new Map((data.hourTotals ?? []).map((total) => [total.board_id, total]))
	);

	function prioridade(board: HomeBoard): number {
		if (board.owner_id === data.userId) return 0;
		const papel = board.members.find((item) => item.user_id === data.userId)?.role;
		return papel === 'admin' ? 1 : papel === 'member' ? 2 : 3;
	}

	const projetos = $derived(
		[...data.boards].sort(
			(a, b) => prioridade(a) - prioridade(b) || a.title.localeCompare(b.title, 'pt-BR')
		)
	);

	function totalDeTarefas(board: HomeBoard): number {
		return board.columns.reduce((total, column) => total + column.tasks.length, 0);
	}

	function tarefasConcluidas(board: HomeBoard): number {
		return board.columns
			.filter((column) => column.status === 'done')
			.reduce((total, column) => total + column.tasks.length, 0);
	}

	function papel(board: HomeBoard): string {
		if (board.owner_id === data.userId) return 'Dono';
		const membro = board.members.find((item) => item.user_id === data.userId);
		const rotulos: Record<string, string> = {
			owner: 'Dono',
			admin: 'Administrador',
			member: 'Membro',
			viewer: 'Leitor'
		};
		return membro ? (rotulos[membro.role] ?? 'Membro') : 'Leitor';
	}
</script>

<svelte:head>
	<title>Projetos | UniLaunch</title>
	<meta name="description" content="Todos os projetos a que você tem acesso na plataforma." />
</svelte:head>

<main class="projetos-page">
	<header class="page-head">
		<h1>Projetos</h1>
		<p>Todos os quadros a que você tem acesso. Abra um para ver as tarefas e o quadro completo.</p>
	</header>

	{#if data.unavailable}
		<section class="notice alert" role="alert">
			<h2>Não foi possível carregar seus projetos</h2>
			<p>O serviço de projetos está indisponível no momento. Tente novamente em instantes.</p>
			<a class="text-link" href="/projetos">Tentar novamente</a>
		</section>
	{:else if data.boards.length === 0}
		<section class="notice">
			<h2>Nenhum projeto por aqui ainda</h2>
			<p>
				Quando você criar um projeto ou for adicionado a um quadro, ele aparece nesta lista.
			</p>
			<a class="text-link" href="/">Ir para o Kanban</a>
		</section>
	{:else}
		<ul class="projetos" aria-label="Seus projetos">
			{#each projetos as board (board.id)}
				{@const progresso = boardProgress(board.columns)}
				{@const total = totalDeTarefas(board)}
				{@const concluidas = tarefasConcluidas(board)}
				{@const horas = horasPorQuadro.get(board.id)}
				<li class="projeto">
					<div class="projeto-cabecalho">
						<div class="projeto-titulo">
							<h2><a href={`/?board=${board.id}`}>{board.title}</a></h2>
							<p>{board.description ?? 'Sem descrição.'}</p>
						</div>
						<a class="abrir" href={`/?board=${board.id}`}>Abrir quadro</a>
					</div>

					<div class="projeto-metricas">
						<div>
							<span>Progresso</span>
							<strong>{progresso}%</strong>
						</div>
						<div>
							<span>Tarefas</span>
							<strong>{concluidas}/{total}</strong>
						</div>
						<div>
							<span>Equipe</span>
							<strong>{board.members.length}</strong>
						</div>
						<div>
							<span>Horas</span>
							<strong>{horas ? formatHours(horas.total_duration_seconds) : '0h'}</strong>
						</div>
						<div>
							<span>Seu papel</span>
							<strong>{papel(board)}</strong>
						</div>
					</div>

					<progress
						class="barra"
						value={progresso}
						max="100"
						aria-label={`Progresso de ${board.title}: ${progresso}%`}
					></progress>
				</li>
			{/each}
		</ul>
	{/if}
</main>

<style>
	.projetos-page {
		min-height: calc(100vh - 4rem);
		box-sizing: border-box;
		max-width: 78rem;
		margin: 0 auto;
		padding: 2.75rem clamp(1rem, 5vw, 5rem) 5rem;
		background: var(--background);
		color: var(--foreground);
	}

	.page-head {
		padding-bottom: 1.5rem;
		border-bottom: 1px solid var(--border);
	}

	h1 {
		margin: 0;
		font: 700 clamp(2rem, 4vw, 2.75rem) var(--app-font-display);
		letter-spacing: -0.045em;
		line-height: 1.05;
	}

	.page-head p {
		max-width: 42rem;
		margin: 0.5rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.92rem;
		line-height: 1.55;
	}

	.projetos {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.projeto {
		border-bottom: 1px solid var(--border);
		padding: 1.35rem 0 1.1rem;
	}

	.projeto-cabecalho {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
	}

	.projeto-titulo {
		min-width: 0;
	}

	.projeto-titulo h2 {
		margin: 0;
		font: 700 1.1rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.projeto-titulo h2 a {
		color: var(--foreground);
		text-decoration: none;
	}

	.projeto-titulo h2 a:hover {
		color: var(--primary-text);
	}

	.projeto-titulo p {
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.85rem;
		line-height: 1.5;
	}

	.abrir {
		flex: 0 0 auto;
		border: 1px solid var(--border);
		border-radius: 0.4rem;
		padding: 0.45rem 0.8rem;
		color: var(--foreground);
		font-size: 0.8rem;
		font-weight: 600;
		text-decoration: none;
	}

	.abrir:hover {
		border-color: var(--primary);
		color: var(--primary-text);
	}

	.projeto-metricas {
		display: flex;
		flex-wrap: wrap;
		gap: 0.6rem 2.25rem;
		margin-top: 1rem;
	}

	.projeto-metricas div {
		display: grid;
		gap: 0.15rem;
	}

	.projeto-metricas span {
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.projeto-metricas strong {
		font: 600 0.92rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.barra {
		display: block;
		width: 100%;
		height: 0.3rem;
		appearance: none;
		border: 0;
		margin-top: 1rem;
		overflow: hidden;
		border-radius: 1rem;
		background: var(--surface-soft);
	}

	.barra::-webkit-progress-bar {
		background: var(--surface-soft);
	}

	.barra::-webkit-progress-value {
		background: var(--primary);
	}

	.barra::-moz-progress-bar {
		background: var(--primary);
	}

	.notice {
		margin-top: 1.5rem;
		border-left: 2px solid var(--primary);
		padding: 0.9rem 1rem;
		background: var(--surface-soft);
	}

	.notice h2 {
		margin: 0;
		font: 700 1rem var(--app-font-display);
	}

	.notice p {
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.86rem;
		line-height: 1.55;
	}

	.alert {
		border-left-color: var(--destructive);
	}

	.alert h2 {
		color: var(--destructive);
	}

	.text-link {
		display: inline-block;
		margin-top: 0.4rem;
		color: var(--primary-text);
		font-size: 0.82rem;
		font-weight: 600;
		text-decoration: none;
	}

	.text-link:hover {
		text-decoration: underline;
	}

	.abrir:focus-visible,
	.projeto-titulo h2 a:focus-visible,
	.text-link:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	@media (max-width: 640px) {
		.projeto-cabecalho {
			flex-direction: column;
		}

		.abrir {
			align-self: flex-start;
		}
	}
</style>
