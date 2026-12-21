<script lang="ts">
	import type { PageData } from './$types';
	import {
		formatCapturedAt,
		formatDuration,
		screenshotContentUrl,
		type ScreenshotItem
	} from '#lib/screenshots.ts';

	let { data }: { data: PageData } = $props();
	let activeScreenshot = $state<ScreenshotItem | null>(null);

	let tasks = $derived(data.screenshots?.tasks ?? []);
	let totalScreenshots = $derived(data.screenshots?.totalScreenshots ?? 0);
	let totalDuration = $derived(
		tasks.reduce((total, task) => total + task.totalDurationSeconds, 0)
	);

	function changeBoard(event: Event) {
		const select = event.currentTarget as HTMLSelectElement;
		select.form?.requestSubmit();
	}
</script>

<svelte:head>
	<title>Acompanhamento | UniLaunch</title>
	<meta
		name="description"
		content="Capturas de tela do desenvolvimento agrupadas por tarefa."
	/>
</svelte:head>

<main class="monitor-page">
	<header class="page-header">
		<div>
			<p class="eyebrow">Evidências de desenvolvimento</p>
			<h1>Acompanhamento</h1>
			<p class="subtitle">
				Capturas periódicas feitas pelo Platform Companion enquanto o trabalho estava em andamento.
			</p>
		</div>

		{#if data.boards.length > 0}
			<form method="GET" class="board-picker">
				<label for="board-select">Projeto</label>
				<select id="board-select" name="board" onchange={changeBoard}>
					{#each data.boards as board (board.id)}
						<option value={board.id} selected={board.id === data.selectedBoardId}>
							{board.title}
						</option>
					{/each}
				</select>
				<noscript><button type="submit">Ver</button></noscript>
			</form>
		{/if}
	</header>

	{#if data.unavailable}
		<section class="empty-state">
			<h2>Não foi possível carregar</h2>
			<p>O serviço de acompanhamento está indisponível. Tente novamente em instantes.</p>
		</section>
	{:else if data.boards.length === 0}
		<section class="empty-state">
			<h2>Nenhum projeto por aqui</h2>
			<p>Você ainda não participa de um projeto com capturas.</p>
		</section>
	{:else if data.error}
		<section class="empty-state">
			<h2>Capturas indisponíveis</h2>
			<p>{data.error}</p>
		</section>
	{:else}
		<section class="summary" aria-label="Resumo das capturas">
			<div>
				<strong>{totalScreenshots}</strong>
				<span>capturas</span>
			</div>
			<div>
				<strong>{tasks.length}</strong>
				<span>tarefas com evidências</span>
			</div>
			<div>
				<strong>{formatDuration(totalDuration)}</strong>
				<span>tempo registrado</span>
			</div>
		</section>

		{#if tasks.length === 0}
			<section class="empty-state bordered">
				<h2>Nenhuma captura ainda</h2>
				<p>
					Quando o responsável iniciar um trabalho pelo Platform Companion, as capturas
					aparecerão aqui agrupadas por tarefa.
				</p>
			</section>
		{:else}
			<div class="task-groups">
				{#each tasks as task (task.taskId ?? task.taskTitle)}
					<section class="task-group" aria-labelledby={`task-${task.taskId ?? task.taskTitle}`}>
						<header class="task-group-header">
							<div class="task-identity">
								<h2 id={`task-${task.taskId ?? task.taskTitle}`}>{task.taskTitle}</h2>
								<div class="task-tags">
									{#if task.columnName}
										<span class="tag column">{task.columnName}</span>
									{/if}
									{#if task.assignee}
										<span class="tag assignee">
											◉ {task.assignee.nome || task.assignee.email}
										</span>
									{:else if task.taskId}
										<span class="tag">Sem responsável</span>
									{:else}
										<span class="tag archived">Tarefa arquivada</span>
									{/if}
								</div>
							</div>
							<div class="task-stats">
								<strong>{formatDuration(task.totalDurationSeconds)}</strong>
								<span>{task.screenshots.length} captura{task.screenshots.length === 1 ? '' : 's'}</span>
							</div>
						</header>

						<ul class="capture-grid">
							{#each task.screenshots as screenshot (screenshot.id)}
								<li>
									<button
										type="button"
										class="capture"
										onclick={() => (activeScreenshot = screenshot)}
										aria-label={`Ampliar captura de ${formatCapturedAt(screenshot.capturedAt)}`}
									>
										<img
											src={screenshotContentUrl(screenshot.id)}
											alt={`Captura de tela de ${task.taskTitle} em ${formatCapturedAt(screenshot.capturedAt)}`}
											loading="lazy"
											width={screenshot.width || undefined}
											height={screenshot.height || undefined}
										/>
										<span class="capture-footer">
											<span>{formatCapturedAt(screenshot.capturedAt)}</span>
											<span>{screenshot.user.nome || screenshot.user.email}</span>
										</span>
									</button>
								</li>
							{/each}
						</ul>
					</section>
				{/each}
			</div>
		{/if}
	{/if}
</main>

{#if activeScreenshot}
	<button
		class="lightbox-backdrop"
		type="button"
		aria-label="Fechar captura"
		onclick={() => (activeScreenshot = null)}
	></button>
	<dialog open class="lightbox" aria-label="Captura ampliada">
		<header>
			<div>
				<strong>{activeScreenshot.taskTitle}</strong>
				<span>{formatCapturedAt(activeScreenshot.capturedAt)}</span>
			</div>
			<button type="button" aria-label="Fechar" onclick={() => (activeScreenshot = null)}>×</button>
		</header>
		<img
			src={screenshotContentUrl(activeScreenshot.id)}
			alt={`Captura ampliada de ${activeScreenshot.taskTitle}`}
		/>
	</dialog>
{/if}

<style>
	.monitor-page {
		min-height: calc(100vh - 4.5rem);
		padding: 2rem 1.85rem 3rem;
		background: var(--background);
		color: var(--foreground);
	}

	.page-header {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 1.25rem;
		margin-bottom: 1.75rem;
	}

	.eyebrow {
		margin: 0 0 0.45rem;
		color: var(--brand-strong);
		font-size: 0.72rem;
		font-weight: 800;
		letter-spacing: 0.09em;
		text-transform: uppercase;
	}

	h1 {
		margin: 0;
		font: 800 1.7rem var(--app-font-display);
		letter-spacing: -0.04em;
	}

	.subtitle {
		max-width: 42rem;
		margin: 0.45rem 0 0;
		color: var(--text-muted);
		font-size: 0.86rem;
		line-height: 1.55;
	}

	.board-picker {
		display: flex;
		align-items: center;
		gap: 0.6rem;
	}

	.board-picker label {
		color: var(--text-muted);
		font-size: 0.78rem;
		font-weight: 700;
	}

	.board-picker select {
		min-width: 13rem;
		border: 1px solid var(--kanban-select-border);
		border-radius: 0.8rem;
		padding: 0.55rem 0.8rem;
		background: var(--kanban-select-bg);
		color: var(--foreground);
		font: 600 0.84rem var(--app-font-display);
		outline: none;
	}

	.summary {
		display: flex;
		flex-wrap: wrap;
		gap: 0.75rem;
		margin-bottom: 1.75rem;
	}

	.summary > div {
		display: grid;
		gap: 0.15rem;
		min-width: 9rem;
		border: 1px solid var(--border-default);
		border-radius: 1rem;
		padding: 0.8rem 1rem;
		background: var(--evidence-summary-bg);
	}

	.summary strong {
		font: 800 1.2rem var(--app-font-display);
		letter-spacing: -0.03em;
	}

	.summary span {
		color: var(--text-muted);
		font-size: 0.7rem;
	}

	.task-groups {
		display: grid;
		gap: 1.25rem;
	}

	.task-group {
		border: 1px solid var(--border-default);
		border-radius: 1.15rem;
		padding: 1.15rem;
		background: var(--evidence-group-bg);
	}

	.task-group-header {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.9rem;
		margin-bottom: 1rem;
	}

	.task-identity h2 {
		margin: 0 0 0.5rem;
		font: 800 1rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.task-tags {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}

	.tag {
		border-radius: 999px;
		padding: 0.22rem 0.6rem;
		background: var(--evidence-tag-bg);
		color: var(--evidence-tag-fg);
		font-size: 0.67rem;
		font-weight: 700;
	}

	.tag.column {
		background: var(--evidence-tag-column-bg);
		color: var(--evidence-tag-column-fg);
	}

	.tag.archived {
		background: var(--evidence-tag-archived-bg);
		color: var(--evidence-tag-archived-fg);
	}

	.task-stats {
		display: grid;
		gap: 0.1rem;
		text-align: right;
	}

	.task-stats strong {
		color: var(--brand-strong);
		font: 800 0.95rem var(--app-font-display);
	}

	.task-stats span {
		color: var(--text-muted);
		font-size: 0.68rem;
	}

	.capture-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr));
		gap: 0.75rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.capture {
		display: grid;
		width: 100%;
		overflow: hidden;
		border: 1px solid var(--border-default);
		border-radius: 0.9rem;
		padding: 0;
		background: var(--evidence-capture-bg);
		color: inherit;
		cursor: zoom-in;
		text-align: left;
	}

	.capture:hover {
		border-color: var(--border-focus);
	}

	.capture img {
		display: block;
		width: 100%;
		aspect-ratio: 16 / 10;
		object-fit: cover;
		background: var(--evidence-capture-img-bg);
	}

	.capture-footer {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 0.35rem;
		padding: 0.6rem 0.7rem;
		color: var(--text-muted);
		font-size: 0.67rem;
	}

	.empty-state {
		display: grid;
		justify-items: center;
		gap: 0.4rem;
		padding: 4rem 1rem;
		text-align: center;
	}

	.empty-state.bordered {
		border: 1px dashed var(--border-default);
		border-radius: 1rem;
	}

	.empty-state h2 {
		margin: 0;
		font: 800 1.1rem var(--app-font-display);
	}

	.empty-state p {
		max-width: 32rem;
		margin: 0;
		color: var(--text-muted);
		font-size: 0.84rem;
	}

	.lightbox-backdrop {
		position: fixed;
		z-index: 30;
		inset: 0;
		border: 0;
		background: var(--scrim-bg);
		backdrop-filter: blur(5px);
	}

	.lightbox {
		position: fixed;
		z-index: 31;
		top: 50%;
		left: 50%;
		width: min(90vw, 80rem);
		max-height: 92vh;
		box-sizing: border-box;
		overflow: auto;
		transform: translate(-50%, -50%);
		border: 1px solid var(--border-strong);
		border-radius: 1rem;
		padding: 0.85rem;
		background: var(--evidence-lightbox-bg);
		color: var(--foreground);
		box-shadow: var(--modal-shadow);
	}

	.lightbox header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 1rem;
		margin-bottom: 0.7rem;
	}

	.lightbox header div {
		display: grid;
		gap: 0.15rem;
	}

	.lightbox header strong {
		font: 800 0.92rem var(--app-font-display);
	}

	.lightbox header span {
		color: var(--text-muted);
		font-size: 0.72rem;
	}

	.lightbox header button {
		border: 0;
		background: transparent;
		color: var(--text-muted);
		cursor: pointer;
		font-size: 1.5rem;
		line-height: 1;
	}

	.lightbox img {
		display: block;
		max-width: 100%;
		margin: 0 auto;
		border-radius: 0.6rem;
	}

	@media (max-width: 720px) {
		.monitor-page {
			padding: 1.35rem 1rem 2rem;
		}

		.task-stats {
			text-align: left;
		}
	}
</style>
