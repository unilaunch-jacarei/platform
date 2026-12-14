<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { replaceState } from '$app/navigation';
	import {
		activeBoardFilterCount,
		boardFilterOptions,
		boardFiltersQuery,
		boardHrefWithFilters,
		countBoardTasks,
		emptyBoardFilters,
		filterBoardColumns,
		hasActiveBoardFilters,
		isBoardFilterEmpty,
		type BoardFilters
	} from '#lib/board-filters.ts';
	import {
		boardProgress,
		PRIORITY_OPTIONS,
		taskChip,
		type HomeBoard,
		type HomePriority as Priority
	} from '#lib/boards.ts';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import TaskDrawer from '#lib/components/organisms/TaskDrawer/TaskDrawer.svelte';
	import { formatHours } from '#lib/hours.ts';
	import { authorDisplayName } from '#lib/social.ts';
	import { applyTaskChange } from '#lib/task-edit.ts';
	import { formatTaskDateTime, formatTaskShortDate, type TaskMutation } from '#lib/task-detail.ts';
	import { tick, untrack } from 'svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData } = $props();

	let board = $state<HomeBoard | null>(untrack(() => data.board));
	$effect(() => {
		board = data.board;
	});
	let filters = $state<BoardFilters>(untrack(() => data.filters ?? emptyBoardFilters()));
	$effect(() => {
		filters = data.filters ?? emptyBoardFilters();
	});
	let columns = $derived(board?.columns ?? []);
	let filteredColumns = $derived(filterBoardColumns(columns, filters, data.userId));
	let activeFilterCount = $derived(activeBoardFilterCount(filters));
	let filterQuery = $derived(boardFiltersQuery(filters));
	let filterOptions = $derived(boardFilterOptions(columns));
	let totalTaskCount = $derived(countBoardTasks(columns));
	let visibleTaskCount = $derived(countBoardTasks(filteredColumns));
	let filteredEmpty = $derived(isBoardFilterEmpty(filteredColumns, filters));
	let members = $derived(
		(board?.members ?? []).filter((member) => member.role !== 'viewer')
	);
	// Menção alcança todo mundo que participa do Quadro, inclusive quem só lê.
	let boardMembers = $derived(board?.members ?? []);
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
	let totalOwnSeconds = $derived(
		hourTotals.reduce((total, item) => total + item.total_duration_seconds, 0)
	);

	let responsibleOptions = $derived.by(() => {
		const options = [...boardMembers]
			.sort((left, right) =>
				authorDisplayName(left).localeCompare(authorDisplayName(right), 'pt-BR')
			)
			.map((member) => ({ value: member.user_id, label: authorDisplayName(member) }));
		if (
			filters.resp &&
			filters.resp !== 'me' &&
			filters.resp !== 'none' &&
			!options.some((option) => option.value === filters.resp)
		) {
			options.push({ value: filters.resp, label: 'Pessoa não listada neste quadro' });
		}
		return options;
	});
	let areaOptions = $derived(withSelectedIds(filterOptions.areas, filters.area));
	let technologyOptions = $derived(
		withSelectedIds(filterOptions.technologies, filters.tec)
	);
	const priorityFilterOptions = PRIORITY_OPTIONS.map((option) => ({
		id: option.value,
		name: option.label
	}));
	let areaSummary = $derived(selectedSummary(filters.area, areaOptions));
	let technologySummary = $derived(selectedSummary(filters.tec, technologyOptions));
	let prioritySummary = $derived(selectedSummary(filters.prio, priorityFilterOptions));

	function withSelectedIds<T extends { id: string; name: string }>(
		options: T[],
		selected: string[]
	): { id: string; name: string }[] {
		const merged: { id: string; name: string }[] = [...options];
		for (const id of selected) {
			if (!merged.some((option) => option.id === id)) {
				merged.push({ id, name: `Seleção atual (${id.slice(0, 6)})` });
			}
		}
		return merged;
	}

	function selectedSummary(
		selected: readonly string[],
		options: readonly { id: string; name: string }[],
		emptyLabel = 'Todas'
	): string {
		if (selected.length === 0) return emptyLabel;
		if (selected.length === 1) {
			return options.find((option) => option.id === selected[0])?.name ?? 'Seleção atual';
		}
		return `${selected.length} selecionadas`;
	}

	let isModalOpen = $state(false);
	let newTaskColumn = $state('');
	let newTaskTitle = $state('');
	let newTaskDescription = $state('');
	let newTaskPriority = $state<Priority>('medium');
	let draggingTaskId = $state<string | null>(null);
	let dropTarget = $state<string | null>(null);
	let moveForm = $state<HTMLFormElement | null>(null);
	let moveTaskId = $state('');
	let moveColumnId = $state('');
	let openTaskId = $state<string | null>(untrack(() => data.taskId ?? null));

	const createEnhance: SubmitFunction = () => async ({ result, update }) => {
		if (result.type === 'success') {
			closeModal();
			await update();
		} else if (result.type === 'redirect') {
			closeModal();
		}
	};

	function openModal(columnId: string) {
		newTaskColumn = columnId;
		newTaskTitle = '';
		newTaskDescription = '';
		newTaskPriority = 'medium';
		isModalOpen = true;
	}

	function memberFor(userId: string | null) {
		if (!userId) return null;
		return members.find((member) => member.user_id === userId) ?? null;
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
		event.preventDefault();
		dropTarget = columnId;
	}

	async function moveTask(event: DragEvent, columnId: string) {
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

	function openTask(taskId: string) {
		if (draggingTaskId) return;
		openTaskId = taskId;
	}

	async function closeTask() {
		const taskId = openTaskId;
		openTaskId = null;
		limparDeepLink(taskId);
		await tick();
		if (!taskId) return;
		document.querySelector<HTMLElement>(`[data-task-open="${taskId}"]`)?.focus();
	}

	function limparDeepLink(taskId: string | null) {
		if (!taskId || data.taskId !== taskId) return;
		const url = new URL(window.location.href);
		url.searchParams.delete('task');
		replaceState(url, {});
	}

	function reflectTaskChange(task: TaskMutation) {
		if (!board) return;
		board = { ...board, columns: applyTaskChange(board.columns, task) };
	}

	function syncFiltersUrl() {
		const href = boardHrefWithFilters(
			window.location.pathname + window.location.search + window.location.hash,
			filters
		);
		replaceState(new URL(href, window.location.origin), {});
	}

	function updateFilters(patch: Partial<BoardFilters>) {
		filters = { ...filters, ...patch };
		syncFiltersUrl();
	}

	function setResponsible(value: string) {
		updateFilters({ resp: value === 'all' ? '' : value });
	}

	function toggleList(field: 'area' | 'tec', id: string, checked: boolean) {
		const current = filters[field];
		const next = checked
			? current.includes(id)
				? current
				: [...current, id]
			: current.filter((value) => value !== id);
		updateFilters({ [field]: next });
	}

	function togglePriority(priority: Priority, checked: boolean) {
		const next = checked
			? filters.prio.includes(priority)
				? filters.prio
				: [...filters.prio, priority]
			: filters.prio.filter((value) => value !== priority);
		updateFilters({ prio: next });
	}

	function clearFilters() {
		filters = emptyBoardFilters();
		syncFiltersUrl();
		void tick().then(() => document.getElementById('board-filter-search')?.focus());
	}

	function closeFilterMenuOnEscape(event: KeyboardEvent) {
		if (event.key !== 'Escape') return;
		const summary = event.currentTarget as HTMLElement;
		const details = summary.closest('details');
		if (!details?.open) return;
		details.open = false;
		summary.focus();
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
		<input type="hidden" name="board_id" value={board?.id ?? ''} />
		<input type="hidden" name="filters" value={filterQuery} />
	</form>

	{#if form?.error}
		<p class="alert" role="alert">{form.error}</p>
	{/if}

	{#if board}
		<section class="project-overview" aria-labelledby="project-title">
			<nav aria-label="Caminho do projeto" class="breadcrumb">
				<span>‹</span> <a href="/projetos">Projetos</a> <b>/</b> <strong>{board.title}</strong>
			</nav>
			<div class="overview-row">
				<div class="project-details">
					<div class="project-icon" aria-hidden="true">⌘</div>
					<div>
						<h1 id="project-title">{board.title}</h1>
						<p>{board.description ?? 'Quadro de tarefas'}</p>
					</div>
				</div>
				<div class="project-meta">
					<div class="project-progress" aria-label={`Progresso do projeto: ${progress}%`}>
						<div class="progress"><i style={`width: ${progress}%`}></i></div>
						<strong>{progress}%</strong>
					</div>
					<div class="work-hours">
						<strong>{formatHours(totalOwnSeconds)}</strong>
						<span>acumuladas via Companion</span>
					</div>
				</div>
			</div>
		</section>


		<section class="filter-bar" aria-labelledby="board-filters-title">
			<div class="filter-bar-head">
				<h2 id="board-filters-title">Filtros do quadro</h2>
				{#if activeFilterCount > 0}
					<span class="filter-active-count">{activeFilterCount} ativo(s)</span>
				{/if}
				<p class="filter-status" role="status" aria-live="polite">
					{#if activeFilterCount > 0}
						{visibleTaskCount} de {totalTaskCount} tarefa(s) visível(is)
					{:else}
						{totalTaskCount} tarefa(s) no quadro
					{/if}
				</p>
				{#if activeFilterCount > 0}
					<button type="button" class="clear-filters" onclick={clearFilters}>
						Limpar todos os filtros
					</button>
				{/if}
			</div>

			<div class="filter-controls" role="group" aria-label="Campos de filtro">
				<div class="filter-field filter-search">
					<label for="board-filter-search">Buscar</label>
					<input
						id="board-filter-search"
						type="search"
						name="q"
						placeholder="Título ou descrição"
						value={filters.q}
						oninput={(event) => updateFilters({ q: event.currentTarget.value })}
						autocomplete="off"
					/>
				</div>

				<div class="filter-field">
					<label for="board-filter-resp">Responsável</label>
					<select
						id="board-filter-resp"
						value={filters.resp === '' ? 'all' : filters.resp}
						onchange={(event) => setResponsible(event.currentTarget.value)}
					>
						<option value="all">Todas</option>
						<option value="me">Minhas tarefas</option>
						<option value="none">Sem responsável</option>
						{#each responsibleOptions as option (option.value)}
							<option value={option.value}>{option.label}</option>
						{/each}
					</select>
				</div>

				<div class="filter-field">
					<span class="filter-label" aria-hidden="true">Área</span>
					<details class="filter-menu" name="board-filters">
						<summary onkeydown={closeFilterMenuOnEscape}>
							<span class="filter-menu-value">
								<span class="sr-only">Área: </span>{areaSummary}
							</span>
							{#if filters.area.length > 0}
								<span class="filter-badge" aria-hidden="true">{filters.area.length}</span>
							{/if}
							<span class="filter-chevron" aria-hidden="true">▾</span>
						</summary>
						<div class="filter-menu-panel">
							<fieldset>
								<legend>Área</legend>
								{#if areaOptions.length === 0}
									<p class="filter-menu-empty">
										Nenhuma tarefa classificada por área neste quadro.
									</p>
								{:else}
									{#each areaOptions as option (option.id)}
										<label class="filter-option">
											<input
												type="checkbox"
												checked={filters.area.includes(option.id)}
												onchange={(event) =>
													toggleList('area', option.id, event.currentTarget.checked)}
											/>
											<span>{option.name}</span>
										</label>
									{/each}
								{/if}
							</fieldset>
						</div>
					</details>
				</div>

				<div class="filter-field">
					<span class="filter-label" aria-hidden="true">Tecnologias</span>
					<details class="filter-menu" name="board-filters">
						<summary onkeydown={closeFilterMenuOnEscape}>
							<span class="filter-menu-value">
								<span class="sr-only">Tecnologias: </span>{technologySummary}
							</span>
							{#if filters.tec.length > 0}
								<span class="filter-badge" aria-hidden="true">{filters.tec.length}</span>
							{/if}
							<span class="filter-chevron" aria-hidden="true">▾</span>
						</summary>
						<div class="filter-menu-panel">
							<fieldset>
								<legend>Tecnologias</legend>
								{#if technologyOptions.length === 0}
									<p class="filter-menu-empty">
										Nenhuma tecnologia associada a tarefas deste quadro.
									</p>
								{:else}
									{#each technologyOptions as option (option.id)}
										<label class="filter-option">
											<input
												type="checkbox"
												checked={filters.tec.includes(option.id)}
												onchange={(event) =>
													toggleList('tec', option.id, event.currentTarget.checked)}
											/>
											<span>{option.name}</span>
										</label>
									{/each}
								{/if}
							</fieldset>
						</div>
					</details>
				</div>

				<div class="filter-field">
					<span class="filter-label" aria-hidden="true">Prioridade</span>
					<details class="filter-menu" name="board-filters">
						<summary onkeydown={closeFilterMenuOnEscape}>
							<span class="filter-menu-value">
								<span class="sr-only">Prioridade: </span>{prioritySummary}
							</span>
							{#if filters.prio.length > 0}
								<span class="filter-badge" aria-hidden="true">{filters.prio.length}</span>
							{/if}
							<span class="filter-chevron" aria-hidden="true">▾</span>
						</summary>
						<div class="filter-menu-panel">
							<fieldset>
								<legend>Prioridade</legend>
								{#each PRIORITY_OPTIONS as option (option.value)}
									<label class="filter-option">
										<input
											type="checkbox"
											checked={filters.prio.includes(option.value)}
											onchange={(event) =>
												togglePriority(option.value, event.currentTarget.checked)}
										/>
										<span>{option.label}</span>
									</label>
								{/each}
							</fieldset>
						</div>
					</details>
				</div>
			</div>
		</section>

		{#if filteredEmpty}
			<section class="filter-empty" aria-labelledby="filter-empty-title">
				<h2 id="filter-empty-title">Nenhuma tarefa encontrada</h2>
				<p role="status" aria-live="polite">
					Nenhuma tarefa deste quadro corresponde aos filtros aplicados. Ajuste os filtros ou
					limpe todos para ver o quadro completo.
				</p>
				<button type="button" class="clear-filters primary-action" onclick={clearFilters}>
					Limpar todos os filtros
				</button>
			</section>
		{:else}
			<section class="board-scroll" aria-label="Quadro Kanban">
				<div
					class="board"
					style={`grid-template-columns: repeat(${Math.max(filteredColumns.length, 1)}, minmax(15rem, 1fr));`}
				>
					{#each filteredColumns as column (column.id)}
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
									<span
										aria-label={`${column.tasks.length} ${column.tasks.length === 1 ? 'tarefa' : 'tarefas'}`}
									>
										{column.tasks.length}
									</span>
								</div>
								<button
									class="add-card"
									type="button"
									aria-label={`Adicionar tarefa em ${column.name}`}
									onclick={() => openModal(column.id)}
								>
									+
								</button>
							</header>

							<div class="column-body">
								{#each column.tasks as task (task.id)}
									{@const responsavel = memberFor(task.assignee_id)}
									{@const movidaEm = formatTaskShortDate(task.moved_at)}
									{@const instanteMovimentacao = formatTaskDateTime(task.moved_at)}
									{@const chip = taskChip(task)}
									<article
										class:dragging={draggingTaskId === task.id}
										class="task-card"
										draggable="true"
										ondragstart={(event) => startDrag(event, task.id)}
										ondragend={finishDrag}
									>
										<header class="task-header">
											<h3>
												<button
													type="button"
													class="task-open"
													data-task-open={task.id}
													aria-haspopup="dialog"
													onclick={() => openTask(task.id)}
												>
													{task.title}
												</button>
											</h3>
											<form method="POST" action="?/delete" use:enhance class="task-delete">
												<input type="hidden" name="task_id" value={task.id} />
												<input type="hidden" name="board_id" value={board.id} />
												<input type="hidden" name="filters" value={filterQuery} />
												<button type="submit" aria-label={`Excluir ${task.title}`} title="Excluir">
													×
												</button>
											</form>
										</header>
										{#if chip}
											<div class="task-taxonomy" role="group" aria-label={chip.label}>
												{#if chip.area}
													<span class="taxonomy-chip area">
														<span class="sr-only">Área: </span>{chip.area}
													</span>
												{/if}
												{#each chip.technologies as technology (technology)}
													<span class="taxonomy-chip technology">{technology}</span>
												{/each}
												{#if chip.extra > 0}
													<span
														class="taxonomy-chip more"
														aria-label={`Mais ${chip.extra} tecnologias`}
													>
														+{chip.extra}
													</span>
												{/if}
											</div>
										{/if}
										<div class="task-card-meta">
											<p class="task-assignee-readonly">
												{#if responsavel}
													<span class="task-assignee-foto" aria-hidden="true">
														<ImagemDePerfil
															nome={responsavel.nome ?? ''}
															email={responsavel.email}
															imagem={responsavel.imagem}
															tamanho={64}
															classe="h-full w-full"
														/>
													</span>
													<span class="task-assignee-name">{authorDisplayName(responsavel)}</span>
												{:else}
													<span class="task-unassigned">Sem responsável</span>
												{/if}
											</p>
											{#if movidaEm}
												<time
													class="task-moved"
													datetime={task.moved_at ?? undefined}
													title={instanteMovimentacao ?? undefined}
													aria-label={`Última movimentação em ${instanteMovimentacao ?? movidaEm}`}
												>
													{movidaEm}
												</time>
											{/if}
										</div>
									</article>
								{:else}
									<p class="column-empty">
										{activeFilterCount > 0
											? 'Nenhuma tarefa com os filtros atuais.'
											: 'Nenhuma tarefa.'}
									</p>
								{/each}
							</div>
						</section>
					{:else}
						<p class="column-empty">Este quadro ainda não possui colunas.</p>
					{/each}
				</div>
			</section>
		{/if}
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

{#if openTaskId}
	<TaskDrawer
		taskId={openTaskId}
		{columns}
		{members}
		{boardMembers}
		canEdit={canEditTasks}
		canModerate={currentRole === 'owner' || currentRole === 'admin'}
		onClose={closeTask}
		onSaved={reflectTaskChange}
	/>
{/if}

{#if isModalOpen}
	<button class="modal-backdrop" type="button" aria-label="Fechar nova tarefa" onclick={closeModal}
	></button>
	<dialog open class="task-modal" aria-labelledby="modal-title">
		<form method="POST" action="?/create" use:enhance={createEnhance} class="task-form">
			<input type="hidden" name="column_id" value={newTaskColumn} />
			<input type="hidden" name="board_id" value={board?.id ?? ''} />
			<input type="hidden" name="filters" value={filterQuery} />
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
					{#each PRIORITY_OPTIONS as option (option.value)}
						<option value={option.value}>{option.label}</option>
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

	.alert {
		margin: 0;
		padding: 0.7rem 1.85rem;
		font-size: 0.85rem;
		background: color-mix(in srgb, var(--destructive) 12%, transparent);
		color: var(--destructive);
	}

	.project-overview {
		position: relative;
		min-height: 8.7rem;
		box-sizing: border-box;
		padding: 1.5rem clamp(1rem, 5vw, 5rem) 1.25rem;
		border-bottom: 1px solid var(--border);
		background: var(--card);
	}

	.breadcrumb {
		display: flex;
		align-items: center;
		gap: 0.55rem;
		color: var(--muted-foreground);
		font-size: 0.82rem;
		font-weight: 500;
	}

	.breadcrumb a {
		color: var(--muted-foreground);
		text-decoration: none;
	}

	.breadcrumb a:hover {
		color: var(--foreground);
	}

	.breadcrumb span {
		font-size: 1.45rem;
		line-height: 0.6;
	}

	.breadcrumb b {
		color: var(--muted-foreground);
	}

	.breadcrumb strong {
		color: var(--foreground);
	}

	.overview-row {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 1rem 1.5rem;
		margin-top: 1.1rem;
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
		border: 1px solid var(--border);
		border-radius: 50%;
		background: var(--surface-soft);
		color: var(--primary-text);
		font-size: 1.65rem;
		font-weight: 800;
		transform: rotate(-14deg);
	}

	.project-details h1 {
		margin: 0 0 0.15rem;
		font: 700 clamp(1.35rem, 2.4vw, 1.6rem) var(--app-font-display);
		letter-spacing: -0.035em;
	}

	.project-details p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.project-meta {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 0.55rem;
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
		background: var(--surface-soft);
	}

	.progress i {
		display: block;
		height: 100%;
		border-radius: inherit;
		background: var(--primary);
		transition: width 0.2s ease;
	}

	.project-progress > strong {
		color: var(--primary-text);
		font-size: 0.9rem;
	}

	.work-hours {
		display: grid;
		gap: 0.1rem;
		line-height: 1.05;
		text-align: right;
	}

	.work-hours strong {
		color: var(--foreground);
		font: 700 0.95rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.work-hours span {
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.filter-bar {
		padding: 1rem clamp(1rem, 5vw, 5rem) 1.1rem;
		border-bottom: 1px solid var(--border);
		background: color-mix(in srgb, var(--card) 72%, transparent);
	}

	.filter-bar-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.75rem;
		margin-bottom: 0.7rem;
	}

	.filter-bar-head h2 {
		margin: 0;
		color: var(--foreground);
		font: 700 0.92rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.filter-active-count {
		border: 1px solid color-mix(in srgb, var(--primary) 35%, var(--border));
		border-radius: 2rem;
		padding: 0.1rem 0.45rem;
		background: var(--accent-soft);
		color: var(--primary-text);
		font: 600 0.65rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.filter-status {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.75rem;
		font-variant-numeric: tabular-nums;
	}

	.clear-filters {
		margin-left: auto;
		border: 1px solid var(--border);
		border-radius: 0.7rem;
		padding: 0.4rem 0.7rem;
		background: var(--surface-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 600 0.75rem var(--app-font-display);
	}

	.clear-filters:hover {
		border-color: var(--primary);
		color: var(--primary-text);
	}

	.clear-filters:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.clear-filters.primary-action {
		margin-left: 0;
		border-color: transparent;
		padding: 0.62rem 1rem;
		background: var(--primary);
		color: var(--primary-foreground);
		font-size: 0.82rem;
	}

	.filter-controls {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 0.65rem;
	}

	.filter-field {
		position: relative;
		display: grid;
		flex: 1 1 9.5rem;
		gap: 0.35rem;
		min-width: 0;
	}

	.filter-field.filter-search {
		flex: 2 1 15rem;
	}

	.filter-field label,
	.filter-label {
		color: var(--muted-foreground);
		font: 600 0.7rem var(--app-font-display);
	}

	.filter-field input,
	.filter-field select,
	.filter-menu summary {
		width: 100%;
		min-width: 0;
		box-sizing: border-box;
		border: 1px solid var(--border);
		border-radius: 0.7rem;
		padding: 0.55rem 0.7rem;
		background: var(--card);
		color: var(--foreground);
		font: 500 0.82rem var(--app-font-display);
		outline: none;
	}

	.filter-field input::placeholder {
		color: var(--muted-foreground);
		opacity: 0.85;
	}

	.filter-field input:hover,
	.filter-field select:hover,
	.filter-menu summary:hover {
		border-color: var(--border-strong);
	}

	.filter-field input:focus-visible,
	.filter-field select:focus-visible,
	.filter-menu summary:focus-visible {
		border-color: var(--primary);
		box-shadow: 0 0 0 3px var(--ring);
	}

	.filter-menu {
		position: relative;
	}

	.filter-menu summary {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		cursor: pointer;
		list-style: none;
		user-select: none;
	}

	.filter-menu summary::-webkit-details-marker {
		display: none;
	}

	.filter-menu-value {
		flex: 1 1 auto;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.filter-badge {
		display: grid;
		min-width: 1.2rem;
		height: 1.2rem;
		place-items: center;
		border-radius: 2rem;
		padding: 0 0.28rem;
		background: var(--primary);
		color: var(--primary-foreground);
		font-size: 0.65rem;
		font-variant-numeric: tabular-nums;
	}

	.filter-chevron {
		flex: 0 0 auto;
		color: var(--muted-foreground);
		font-size: 0.7rem;
		transition: transform 0.15s ease;
	}

	.filter-menu[open] .filter-chevron {
		transform: rotate(180deg);
	}

	.filter-menu-panel {
		position: absolute;
		z-index: 15;
		top: calc(100% + 0.35rem);
		left: 0;
		width: max-content;
		min-width: 100%;
		max-width: min(20rem, calc(100vw - 2rem));
		max-height: 18rem;
		box-sizing: border-box;
		overflow-y: auto;
		border: 1px solid var(--border-strong);
		border-radius: 0.75rem;
		padding: 0.55rem;
		background: var(--popover);
		color: var(--popover-foreground);
		box-shadow: 0 18px 40px rgba(0, 0, 0, 0.35);
	}

	.filter-controls > .filter-field:last-child .filter-menu-panel {
		left: auto;
		right: 0;
	}

	.filter-menu-panel fieldset {
		display: grid;
		gap: 0.15rem;
		margin: 0;
		padding: 0;
		border: 0;
	}

	.filter-menu-panel legend {
		padding: 0 0 0.3rem;
		color: var(--muted-foreground);
		font: 600 0.68rem var(--app-font-display);
	}

	.filter-option {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		border-radius: 0.45rem;
		padding: 0.35rem 0.4rem;
		color: var(--foreground);
		cursor: pointer;
		font-size: 0.8rem;
		white-space: normal;
	}

	.filter-option:hover {
		background: var(--surface-soft);
	}

	.filter-option:focus-within {
		outline: 2px solid var(--primary);
		outline-offset: 1px;
	}

	.filter-option input[type='checkbox'] {
		flex: 0 0 auto;
		width: 1rem;
		height: 1rem;
		margin: 0;
		accent-color: var(--primary);
	}

	.filter-menu-empty {
		max-width: 14rem;
		margin: 0;
		padding: 0.4rem;
		color: var(--muted-foreground);
		font-size: 0.76rem;
		line-height: 1.4;
	}

	.filter-empty {
		display: grid;
		justify-items: center;
		gap: 0.6rem;
		margin: 1.75rem clamp(1rem, 5vw, 5rem);
		padding: 2.5rem 1.25rem;
		border: 1px dashed var(--border-strong);
		border-radius: 0.75rem;
		background: color-mix(in srgb, var(--card) 70%, transparent);
		text-align: center;
	}

	.filter-empty h2 {
		margin: 0;
		font: 800 1.1rem var(--app-font-display);
		letter-spacing: -0.03em;
	}

	.filter-empty p {
		max-width: 34rem;
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.85rem;
		line-height: 1.5;
	}

	.board-scroll {
		overflow-x: auto;
		padding: 1.75rem clamp(1rem, 5vw, 5rem);
	}

	.board {
		display: grid;
		gap: 1.25rem;
	}

	.task-assignee-foto {
		display: grid;
		width: 1.45rem;
		height: 1.45rem;
		flex: 0 0 auto;
		place-items: center;
		overflow: hidden;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.62rem var(--app-font-display);
	}

	.task-taxonomy {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem;
		margin: 0 0 0.55rem;
	}

	.taxonomy-chip {
		max-width: 100%;
		overflow: hidden;
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.12rem 0.45rem;
		background: var(--surface-soft);
		color: var(--muted-foreground);
		font: 600 0.64rem var(--app-font-display);
		line-height: 1.35;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.taxonomy-chip.area {
		border-color: color-mix(in srgb, var(--primary) 35%, var(--border));
		color: var(--primary-text);
	}

	.taxonomy-chip.more {
		flex: 0 0 auto;
		font-variant-numeric: tabular-nums;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	.task-card-meta {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.6rem;
		margin-top: auto;
	}

	.task-assignee-readonly {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		min-width: 0;
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.task-assignee-name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.task-unassigned {
		color: var(--muted-foreground);
		font-style: italic;
	}

	.task-moved {
		flex: 0 0 auto;
		color: var(--muted-foreground);
		font-size: 0.72rem;
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}

	.kanban-column {
		min-height: 43.8rem;
		border: 1px solid var(--border);
		border-radius: 0.5rem;
		background: color-mix(in srgb, var(--card) 88%, transparent);
		transition: border-color 0.18s, background 0.18s;
	}

	.kanban-column.drop-active {
		border-color: var(--primary);
		background: rgba(120, 89, 255, 0.12);
		box-shadow: inset 0 0 0 1px var(--primary);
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
		background: var(--primary);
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
		background: var(--surface-soft);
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
		background: var(--surface-soft);
	}

	.column-body {
		display: grid;
		gap: 0.65rem;
		padding: 0.65rem;
	}

	.task-card {
		position: relative;
		display: flex;
		min-height: 6rem;
		box-sizing: border-box;
		flex-direction: column;
		padding: 1.05rem;
		border: 1px solid var(--border);
		border-radius: 0.5rem;
		background: var(--card);
		box-shadow: 0 10px 20px rgba(0, 0, 0, 0.07);
		cursor: grab;
		transition: opacity 0.15s, transform 0.15s, border-color 0.15s;
	}

	.task-card:hover {
		border-color: var(--border-strong);
	}

	.task-card:focus-within {
		border-color: var(--border-strong);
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

	.task-open {
		border: 0;
		padding: 0;
		background: transparent;
		color: inherit;
		cursor: pointer;
		font: inherit;
		letter-spacing: inherit;
		text-align: left;
	}

	.task-open::after {
		content: '';
		position: absolute;
		inset: 0;
		border-radius: 0.5rem;
	}

	.task-open:focus-visible {
		outline: none;
	}

	.task-open:focus-visible::after {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.task-card:hover .task-open {
		color: var(--primary-text);
	}

	.task-delete {
		position: relative;
		z-index: 1;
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
		border: 1px solid var(--border);
		border-radius: 0.5rem;
		padding: 1.85rem;
		background: var(--card);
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
		border: 1px solid var(--border);
		border-radius: 0.95rem;
		padding: 0.72rem 0.92rem;
		background: var(--card);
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
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.task-form .create {
		background: var(--primary);
		color: var(--primary-foreground);
	}

	@media (max-width: 780px) {
		.project-overview {
			padding: 1.15rem;
		}

		.project-meta {
			align-items: flex-start;
		}

		.work-hours {
			text-align: left;
		}

		.filter-bar {
			padding: 1rem 1.15rem 1.1rem;
		}

		.filter-controls {
			display: grid;
			grid-template-columns: 1fr;
			align-items: stretch;
		}

		.filter-field.filter-search {
			min-width: 0;
		}

		.filter-menu-panel {
			position: static;
			width: 100%;
			max-width: none;
			margin-top: 0.35rem;
			box-shadow: none;
		}

		.clear-filters {
			margin-left: 0;
		}

		.filter-empty {
			margin: 1.25rem 1.15rem;
			padding: 2rem 1rem;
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
