<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { boardProgress, type HomePriority as Priority } from '#lib/boards.ts';
	import { formatHours } from '#lib/hours.ts';
	import { tick } from 'svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData } = $props();

	const priorityLabels: Record<Priority, string> = {
		low: 'Baixa',
		medium: 'Média',
		high: 'Alta',
		urgent: 'Urgente'
	};

	const priorityOptions: { value: Priority; label: string }[] = [
		{ value: 'low', label: 'Baixa' },
		{ value: 'medium', label: 'Média' },
		{ value: 'high', label: 'Alta' },
		{ value: 'urgent', label: 'Urgente' }
	];

	let board = $derived(data.board);
	let columns = $derived(board?.columns ?? []);
	let members = $derived(
		(board?.members ?? []).filter((member) => member.role !== 'viewer')
	);
	let currentRole = $derived.by(() => {
		if (!board || !data.userId) return null;
		if (board.owner_id === data.userId) return 'owner';
		return board.members.find((member) => member.user_id === data.userId)?.role ?? null;
	});
	let canEditTasks = $derived(
		currentRole === 'owner' || currentRole === 'admin' || currentRole === 'member'
	);
	let progress = $derived(boardProgress(columns));

	let hourTotals = $derived(data.hourTotals ?? []);
	let boardHours = $derived(data.boardHours ?? null);
	let totalOwnSeconds = $derived(
		hourTotals.reduce((total, item) => total + item.total_duration_seconds, 0)
	);

	let isModalOpen = $state(false);
	let newTaskColumn = $state('');
	let newTaskTitle = $state('');
	let newTaskDescription = $state('');
	let newTaskAssignee = $state('');
	let newTaskPriority = $state<Priority>('medium');
	let draggingTaskId = $state<string | null>(null);
	let dropTarget = $state<string | null>(null);
	let moveForm = $state<HTMLFormElement | null>(null);
	let moveTaskId = $state('');
	let moveColumnId = $state('');

	const createEnhance: SubmitFunction = () => async ({ result, update }) => {
		if (result.type === 'success') {
			closeModal();
			await update();
		}
	};

	function priorityClass(priority: Priority) {
		return priority;
	}

	function formatDueDate(value: string | null) {
		if (!value) return null;
		const parsed = new Date(value);
		return Number.isNaN(parsed.getTime())
			? null
			: parsed.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
	}

	function openModal(columnId: string) {
		newTaskColumn = columnId;
		newTaskTitle = '';
		newTaskDescription = '';
		newTaskAssignee = '';
		newTaskPriority = 'medium';
		isModalOpen = true;
	}

	function memberLabel(member: { email: string; nome: string | null }) {
		return member.nome || member.email;
	}

	function memberFor(userId: string | null) {
		if (!userId) return null;
		return members.find((member) => member.user_id === userId) ?? null;
	}

	function submitAssignee(event: Event) {
		const select = event.currentTarget as HTMLSelectElement;
		select.form?.requestSubmit();
	}

	function closeModal() {
		isModalOpen = false;
	}

	function startDrag(event: DragEvent, taskId: string) {
		draggingTaskId = taskId;
		event.dataTransfer?.setData('text/plain', taskId);
		if (event.dataTransfer) event.dataTransfer.effectAllowed = 'move';
	}

	function finishDrag() {
		draggingTaskId = null;
		dropTarget = null;
	}

	function allowDrop(event: DragEvent, columnId: string) {
		if (!canEditTasks) return;
		event.preventDefault();
		dropTarget = columnId;
	}

	async function moveTask(event: DragEvent, columnId: string) {
		if (!canEditTasks) return;
		event.preventDefault();
		const taskId = draggingTaskId ?? event.dataTransfer?.getData('text/plain');
		if (!taskId) {
			finishDrag();
			return;
		}

		moveTaskId = taskId;
		moveColumnId = columnId;
		finishDrag();
		await tick();
		moveForm?.requestSubmit();
	}
</script>

<svelte:head>
	<title>{board ? board.title : 'Kanban'} | UniLaunch</title>
	<meta name="description" content="Quadro Kanban da UniLaunch." />
</svelte:head>

<main class="kanban-page">
	<form
		method="POST"
		action="?/move"
		use:enhance
		bind:this={moveForm}
		class="hidden-form"
		aria-hidden="true"
		tabindex="-1"
	>
		<input type="hidden" name="task_id" value={moveTaskId} />
		<input type="hidden" name="column_id" value={moveColumnId} />
	</form>

	{#if form?.error}
		<p class="alert" role="alert">{form.error}</p>
	{:else if form?.message}
		<p class="notice" role="status">{form.message}</p>
	{/if}

	{#if board}
		<section class="project-overview" aria-labelledby="project-title">
			<nav aria-label="Caminho do projeto" class="breadcrumb">
				<a href="/projetos">‹ Projetos</a> <b>/</b> <strong>{board.title}</strong>
			</nav>
			<div class="project-details">
				<div class="project-icon" aria-hidden="true">⌘</div>
				<div>
					<h1 id="project-title">{board.title}</h1>
					<p>{board.description ?? 'Quadro de tarefas'}</p>
				</div>
			</div>
			<div class="project-progress" aria-label={`Progresso do projeto: ${progress}%`}>
				<div class="progress"><i style={`width: ${progress}%`}></i></div>
				<strong>{progress}%</strong>
			</div>
			<div class="work-hours">
				<strong>{formatHours(totalOwnSeconds)}</strong>
				<span>acumuladas via Companion</span>
			</div>
		</section>


		<section class="hours-panel" aria-label="Horas trabalhadas">
			<details>
				<summary>Horas por projeto</summary>
				{#if hourTotals.length > 0}
					<ul>
						{#each hourTotals as total (total.board_id)}
							<li>
								<strong>{formatHours(total.total_duration_seconds)}</strong>
								<span>{total.board_title}</span>
								<small>{total.sessions_count} sessão(ões)</small>
							</li>
						{/each}
					</ul>
				{:else}
					<p class="hours-empty">Nenhuma hora encerrada pelo Companion ainda.</p>
				{/if}
			</details>
			{#if boardHours}
				<details>
					<summary>Horas da equipe — {boardHours.board_title}</summary>
					<table>
						<thead>
							<tr><th>Pessoa</th><th>Horas</th><th>Sessões</th></tr>
						</thead>
						<tbody>
							{#each boardHours.members as member (member.user.id)}
								<tr>
									<td>{member.user.nome ?? member.user.email}</td>
									<td>{formatHours(member.total_duration_seconds)}</td>
									<td>{member.sessions_count}</td>
								</tr>
							{/each}
						</tbody>
					</table>
					<p class="hours-total">
						Total do projeto: <strong>{formatHours(boardHours.total_duration_seconds)}</strong>
					</p>
				</details>
			{/if}
		</section>

		<section class="board-scroll" aria-label="Quadro Kanban">
			<div
				class="board"
				style={`grid-template-columns: repeat(${Math.max(columns.length, 1)}, minmax(15rem, 1fr));`}
			>
				{#each columns as column (column.id)}
					<section
						class:drop-active={dropTarget === column.id && draggingTaskId !== null}
						class:in-progress={column.status === 'in_progress'}
						class="kanban-column"
						ondragover={(event) => allowDrop(event, column.id)}
						ondragleave={() => dropTarget = null}
						ondrop={(event) => moveTask(event, column.id)}
						aria-labelledby={`${column.id}-heading`}
					>
						<header class="column-heading">
							<div class="heading-name">
								<i></i>
								<h2 id={`${column.id}-heading`}>{column.name}</h2>
								<span>{column.tasks.length}</span>
							</div>
							{#if canEditTasks}<button
								class="add-card"
								type="button"
								aria-label={`Adicionar tarefa em ${column.name}`}
								onclick={() => openModal(column.id)}
							>
								+
							</button>{/if}
						</header>

						<div class="column-body">
							{#each column.tasks as task (task.id)}
								<article
									class:dragging={draggingTaskId === task.id}
									class="task-card"
									draggable={canEditTasks}
									ondragstart={(event) => startDrag(event, task.id)}
									ondragend={finishDrag}
								>
									<header class="task-header">
										<h3>{task.title}</h3>
										{#if canEditTasks}<form method="POST" action="?/delete" use:enhance class="task-delete">
											<input type="hidden" name="task_id" value={task.id} />
											<button type="submit" aria-label={`Excluir ${task.title}`} title="Excluir">
												×
											</button>
										</form>{/if}
									</header>
									{#if task.description}
										<p class="task-description">{task.description}</p>
									{/if}
									{#if canEditTasks}
										<form method="POST" action="?/move" use:enhance class="task-assignee">
											<input type="hidden" name="task_id" value={task.id} />
											<select name="column_id" value={column.id} aria-label={`Mover ${task.title} para a coluna`} onchange={(evento) => evento.currentTarget.form?.requestSubmit()}>
												{#each columns as destino (destino.id)}
													<option value={destino.id}>{destino.name}</option>
												{/each}
											</select>
										</form>
										<form method="POST" action="?/assign" use:enhance class="task-assignee">
											<input type="hidden" name="task_id" value={task.id} />
											<label>
												<span class="sr-only">Responsável por {task.title}</span>
												<select
													name="assignee_id"
													value={task.assignee_id ?? ''}
													onchange={submitAssignee}
													aria-label={`Responsável por ${task.title}`}
												>
													<option value="">Sem responsável</option>
													{#each members as member (member.user_id)}
														<option value={member.user_id}>{memberLabel(member)}</option>
													{/each}
												</select>
											</label>
										</form>
									{:else if memberFor(task.assignee_id)}
										<p class="task-assignee-readonly">
											◉ {memberLabel(memberFor(task.assignee_id)!)}
										</p>
									{/if}
									<div class="task-meta">
										<span class={`priority ${priorityClass(task.priority)}`}>
											⚑ {priorityLabels[task.priority]}
										</span>
										{#if formatDueDate(task.due_date)}
											<span>◷ {formatDueDate(task.due_date)}</span>
										{/if}
									</div>
								</article>
							{:else}
								<p class="column-empty">Nenhuma tarefa.</p>
							{/each}
						</div>
					</section>
				{:else}
					<p class="column-empty">Este quadro ainda não possui colunas.</p>
				{/each}
			</div>
		</section>
	{:else}
		<section class="empty-state">
			<h1>Nenhum quadro por aqui</h1>
			<p>
				{data.unavailable
					? 'Não foi possível carregar seus quadros agora. Tente novamente em instantes.'
					: 'Você ainda não participa de nenhum quadro.'}
			</p>
		</section>
	{/if}
</main>

{#if isModalOpen}
	<button class="modal-backdrop" type="button" aria-label="Fechar nova tarefa" onclick={closeModal}
	></button>
	<dialog open class="task-modal" aria-labelledby="modal-title">
		<form method="POST" action="?/create" use:enhance={createEnhance} class="task-form">
			<input type="hidden" name="column_id" value={newTaskColumn} />
			<header>
				<h2 id="modal-title">Nova tarefa</h2>
				<button type="button" aria-label="Fechar" onclick={closeModal}>×</button>
			</header>
			<label class="field full">
				<span>Título <b>*</b></span>
				<input
					name="title"
					bind:value={newTaskTitle}
					placeholder="Nome da tarefa"
					maxlength="255"
					required
				/>
			</label>
			<label class="field full">
				<span>Descrição</span>
				<textarea
					name="description"
					bind:value={newTaskDescription}
					rows="3"
					placeholder="Descreva a tarefa..."
				></textarea>
			</label>
			<label class="field full">
				<span>Prioridade</span>
				<select name="priority" bind:value={newTaskPriority}>
					{#each priorityOptions as option (option.value)}
						<option value={option.value}>{option.label}</option>
					{/each}
				</select>
			</label>
			<label class="field full">
				<span>Responsável</span>
				<select name="assignee_id" bind:value={newTaskAssignee}>
					<option value="">Sem responsável</option>
					{#each members as member (member.user_id)}
						<option value={member.user_id}>{memberLabel(member)}</option>
					{/each}
				</select>
			</label>
			{#if form?.error}
				<p class="form-error" role="alert">{form.error}</p>
			{/if}
			<footer>
				<button class="cancel" type="button" onclick={closeModal}>Cancelar</button>
				<button class="create" type="submit">Criar tarefa</button>
			</footer>
		</form>
	</dialog>
{/if}

<style>
	:global(body) {
		overflow-x: hidden;
	}

	.hidden-form {
		display: none;
	}

	.kanban-page {
		min-height: calc(100vh - 4.5rem);
		background: var(--background);
		color: var(--foreground);
	}

	.alert,
	.notice {
		margin: 0;
		padding: 0.7rem 1.85rem;
		font-size: 0.85rem;
	}

	.alert {
		background: color-mix(in srgb, var(--destructive) 15%, var(--card));
		color: var(--destructive);
	}

	.notice {
		background: color-mix(in srgb, var(--green) 13%, var(--card));
		color: var(--green);
	}

	.project-overview {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 0.9rem 2rem;
		min-height: 8.7rem;
		box-sizing: border-box;
		padding: 1.35rem 1.85rem 1.25rem;
		border-bottom: 1px solid var(--border);
		background: var(--card);
	}

	.breadcrumb {
		grid-column: 1 / -1;
		display: flex;
		align-items: center;
		gap: 0.55rem;
		color: var(--muted-foreground);
		font-size: 0.96rem;
		font-weight: 500;
	}

	.breadcrumb a {
		color: inherit;
		text-decoration: underline;
	}

	.breadcrumb b {
		color: var(--muted-foreground);
	}

	.breadcrumb strong {
		color: var(--foreground);
	}

	.project-details {
		display: flex;
		gap: 0.9rem;
		align-items: center;
		min-width: 0;
	}

	.project-icon {
		display: grid;
		width: 2.8rem;
		height: 2.8rem;
		place-items: center;
		border: 1px solid var(--border-strong);
		border-radius: 50%;
		background: var(--secondary);
		color: var(--secondary-foreground);
		font-size: 1.65rem;
		font-weight: 800;

	}

	.project-details h1 {
		margin: 0 0 0.15rem;
		font: 800 1.15rem var(--app-font-display);
		letter-spacing: -0.04em;
	}

	.project-details p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.77rem;
	}

	.project-progress {
		display: flex;
		align-items: center;
		gap: 0.65rem;
	}

	.progress {
		width: 7.5rem;
		height: 0.42rem;
		overflow: hidden;
		border-radius: 1rem;
		background: var(--secondary);
	}

	.progress i {
		display: block;
		height: 100%;
		border-radius: inherit;
		background: var(--accent);
		transition: width 0.2s ease;
	}

	.project-progress > strong {
		color: var(--primary);
		font-size: 0.9rem;
	}

	.work-hours {
		display: grid;
		gap: 0.1rem;
		justify-items: end;
		line-height: 1.05;
		text-align: right;
	}

	.work-hours strong {
		color: var(--foreground);
		font: 700 1rem var(--app-font-mono);
		letter-spacing: 0.04em;
	}

	.work-hours span {
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.hours-panel {
		display: grid;
		gap: 0.5rem;
		padding: 0 1.85rem 0.75rem;
	}

	.hours-panel details {
		border: 1px solid var(--border);
		border-radius: 0.9rem;
		background: var(--card);
		padding: 0.7rem 0.9rem;
	}

	.hours-panel summary {
		cursor: pointer;
		color: var(--foreground);
		font: 600 0.82rem var(--app-font-display);
	}

	.hours-panel ul {
		display: grid;
		gap: 0.45rem;
		margin: 0.7rem 0 0;
		padding: 0;
		list-style: none;
	}

	.hours-panel li {
		display: flex;
		align-items: baseline;
		gap: 0.55rem;
		font-size: 0.82rem;
	}

	.hours-panel li strong {
		color: var(--foreground);
	}

	.hours-panel li span {
		color: var(--muted-foreground);
	}

	.hours-panel li small,
	.hours-empty,
	.hours-total {
		color: var(--muted-foreground);
		font-size: 0.75rem;
	}

	.hours-panel li small {
		margin-left: auto;
	}

	.hours-panel table {
		width: 100%;
		margin-top: 0.7rem;
		border-collapse: collapse;
		font-size: 0.8rem;
	}

	.hours-panel th,
	.hours-panel td {
		padding: 0.35rem 0;
		border-bottom: 1px solid var(--border);
		text-align: left;
	}

	.hours-panel th {
		color: var(--muted-foreground);
		font-weight: 500;
	}

	.hours-total {
		margin: 0.6rem 0 0;
	}

	.board-scroll {
		overflow-x: auto;
		padding: 1.9rem 1.85rem;
	}

	.board {
		display: grid;
		gap: 1.25rem;
	}

	.kanban-column.in-progress {
		border-color: var(--accent);
		background: var(--accent-soft);
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	.task-assignee {
		margin: 0.25rem 0 0.55rem;
	}

	.task-assignee select {
		width: 100%;
		border: 1px solid var(--border);
		border-radius: 0.6rem;
		padding: 0.35rem 0.5rem;
		background: var(--secondary);
		color: var(--secondary-foreground);
		font: 600 0.7rem var(--app-font-display);
		outline: none;
	}

	.task-assignee select:focus-visible {
		border-color: var(--accent);
		box-shadow: 0 0 0 2px var(--ring);
	}

	.task-assignee-readonly {
		margin: 0.2rem 0 0.5rem;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.kanban-column {
		min-height: 43.8rem;
		border: 1px solid var(--accent-soft);
		border-radius: 1.15rem;
		background: var(--card);
		transition: border-color 0.18s, background 0.18s;
	}

	.kanban-column.drop-active {
		border-color: var(--accent);
		background: var(--accent-soft);
		box-shadow: inset 0 0 0 1px var(--accent);
	}

	.column-heading {
		display: flex;
		align-items: center;
		justify-content: space-between;
		min-height: 2.75rem;
		padding: 0.72rem 0.82rem 0.45rem;
	}

	.heading-name {
		display: flex;
		align-items: center;
		gap: 0.58rem;
	}

	.heading-name i {
		width: 0.64rem;
		height: 0.64rem;
		border-radius: 50%;
		background: var(--accent);
	}

	.heading-name h2 {
		margin: 0;
		color: var(--foreground);
		font: 800 0.98rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.heading-name span {
		display: grid;
		width: 1.48rem;
		height: 1.48rem;
		place-items: center;
		border-radius: 50%;
		background: var(--secondary);
		color: var(--muted-foreground);
		font-size: 0.73rem;
	}

	.add-card {
		display: grid;
		width: 2rem;
		height: 2rem;
		place-items: center;
		border: 0;
		border-radius: 50%;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 1.3rem;
		line-height: 1;
	}

	.add-card:hover {
		color: var(--foreground);
		background: var(--secondary);
	}

	.column-body {
		display: grid;
		gap: 0.65rem;
		padding: 0.65rem;
	}

	.task-card {
		display: flex;
		min-height: 6rem;
		box-sizing: border-box;
		flex-direction: column;
		padding: 1.05rem;
		border: 1px solid var(--accent-soft);
		border-radius: 1.12rem;
		background: var(--secondary);
		box-shadow: 0 10px 20px rgba(0, 0, 0, 0.07);
		cursor: grab;
		transition: opacity 0.15s, transform 0.15s;
	}

	.task-card.dragging {
		opacity: 0.28;
	}

	.task-card:active {
		cursor: grabbing;
		transform: rotate(1deg);
	}

	.task-header {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.5rem;
	}

	.task-header h3 {
		margin: 0 0 0.44rem;
		color: var(--foreground);
		font: 700 0.94rem var(--app-font-display);
		letter-spacing: -0.035em;
	}

	.task-delete button {
		border: 0;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 1.1rem;
		line-height: 1;
	}

	.task-delete button:hover {
		color: var(--destructive);
	}

	.task-description {
		margin: 0 0 0.4rem;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.task-meta {
		display: flex;
		gap: 0.68rem;
		align-items: center;
		margin-top: auto;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.priority {
		font-weight: 700;
	}

	.priority.low {
		color: var(--green);
	}

	.priority.medium {
		color: var(--yellow);
	}

	.priority.high {
		color: var(--destructive);
	}

	.priority.urgent {
		color: var(--prioridade-urgente);
	}

	.column-empty {
		margin: 0;
		padding: 0.75rem;
		color: var(--muted-foreground);
		font-size: 0.8rem;
	}

	.empty-state {
		display: grid;
		min-height: calc(100vh - 4.5rem);
		place-content: center;
		gap: 0.5rem;
		padding: 2rem;
		text-align: center;
	}

	.empty-state h1 {
		margin: 0;
		font: 800 1.3rem var(--app-font-display);
	}

	.empty-state p {
		margin: 0;
		color: var(--muted-foreground);
	}

	.modal-backdrop {
		position: fixed;
		z-index: 20;
		inset: 0;
		border: 0;
		background: rgba(0, 2, 12, 0.78);
		backdrop-filter: blur(6px);
		cursor: default;
	}

	.task-modal {
		position: fixed;
		z-index: 21;
		top: 50%;
		left: 50%;
		width: min(38rem, calc(100vw - 2rem));
		max-height: calc(100dvh - 2rem);
		box-sizing: border-box;
		overflow-y: auto;
		transform: translate(-50%, -50%);
		border: 1px solid var(--border-strong);
		border-radius: 1.15rem;
		padding: 1.85rem;
		background: var(--popover);
		color: var(--foreground);
		box-shadow: 0 24px 70px rgba(0, 0, 0, 0.6);
	}

	.task-modal header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		margin-bottom: 1.35rem;
	}

	.task-modal h2 {
		margin: 0;
		font: 800 1.18rem var(--app-font-display);
		letter-spacing: -0.04em;
	}

	.task-modal header button {
		display: grid;
		width: 2rem;
		height: 2rem;
		place-items: center;
		border: 0;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 1.55rem;
		line-height: 1;
	}

	.field {
		display: grid;
		gap: 0.5rem;
		color: var(--foreground);
		font-size: 0.78rem;
		font-weight: 700;
	}

	.field.full {
		margin-bottom: 1.15rem;
	}

	.field b {
		color: var(--destructive);
	}

	.field input,
	.field textarea,
	.field select {
		width: 100%;
		box-sizing: border-box;
		border: 1px solid var(--border-strong);
		border-radius: 0.95rem;
		padding: 0.72rem 0.92rem;
		background: var(--input-background);
		color: var(--foreground);
		font: 500 0.9rem var(--app-font-display);
		outline: none;
	}

	.field textarea {
		resize: vertical;
	}

	.form-error {
		margin: 0 0 1rem;
		color: var(--destructive);
		font-size: 0.82rem;
	}

	.task-form footer {
		display: flex;
		justify-content: flex-end;
		gap: 0.65rem;
	}

	.task-form footer button {
		border: 0;
		border-radius: 0.9rem;
		padding: 0.65rem 1.1rem;
		cursor: pointer;
		font: 700 0.85rem var(--app-font-display);
	}

	.task-form .cancel {
		background: var(--secondary);
		color: var(--secondary-foreground);
	}

	.task-form .create {
		background: var(--accent);
		color: var(--accent-foreground);
	}

	@media (max-width: 780px) {
		.project-overview {
			grid-template-columns: minmax(0, 1fr) auto;
			padding: 1.15rem;
		}

		.hours-panel {
			padding: 0 1.15rem 0.75rem;
		}

		.progress {
			width: 4rem;
		}

		.board-scroll {
			padding: 1.75rem 1.15rem;
		}

		.task-modal {
			padding: 1.3rem;
		}
	}
</style>
