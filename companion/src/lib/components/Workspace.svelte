<script lang="ts">
	import BrandIcon from '../../../../frontend/src/lib/components/atoms/BrandIcon/BrandIcon.svelte';
	import type { ActiveSessionView, Project, Task, User } from '../types';
	import { normalizeError } from '../api';
	import { greeting, initials, roleLabel } from '../format';
	import Icon from './Icon.svelte';
	import ActiveWork from './ActiveWork.svelte';
	import StartWorkDialog from './StartWorkDialog.svelte';
	import TaskCard from './TaskCard.svelte';

	let {
		user,
		projects,
		tasks,
		active,
		now,
		stopping = false,
		onStart,
		onStop,
		onLogout,
		onRefresh
	}: {
		user: User;
		projects: Project[];
		tasks: Task[];
		active: ActiveSessionView | null;
		now: number;
		stopping?: boolean;
		onStart: (taskId: string) => Promise<void>;
		onStop: () => void;
		onLogout: () => void;
		onRefresh: () => void;
	} = $props();

	let selectedProjectId = $state<'all' | string>('all');
	let pendingTask = $state<Task | null>(null);
	let startBusy = $state(false);
	let startError = $state<string | null>(null);

	let selectedProject = $derived(
		selectedProjectId === 'all'
			? null
			: (projects.find((project) => project.id === selectedProjectId) ?? null)
	);
	let filteredTasks = $derived(
		selectedProjectId === 'all'
			? tasks
			: tasks.filter((task) => task.boardId === selectedProjectId)
	);
	let tasksByBoard = $derived.by(() => {
		const groups = new Map<string, Task[]>();
		for (const task of filteredTasks) {
			const group = groups.get(task.boardId) ?? [];
			group.push(task);
			groups.set(task.boardId, group);
		}
		return [...groups.entries()];
	});

	function chooseProject(projectId: 'all' | string) {
		selectedProjectId = projectId;
	}

	function requestStart(task: Task) {
		startError = null;
		pendingTask = task;
	}

	async function confirmStart() {
		if (!pendingTask) return;
		startBusy = true;
		startError = null;
		try {
			await onStart(pendingTask.id);
			pendingTask = null;
		} catch (caught) {
			startError = normalizeError(caught).message;
		} finally {
			startBusy = false;
		}
	}
</script>

<div class="app-shell">
	<aside class="sidebar">
		<header class="brand">
			<BrandIcon size="sm" />
			<div>
				<strong>UniLaunch</strong>
				<span>Platform Companion</span>
			</div>
		</header>

		<nav aria-label="Projetos">
			<p class="nav-label">Projetos</p>
			<button
				type="button"
				class:selected={selectedProjectId === 'all'}
				aria-pressed={selectedProjectId === 'all'}
				class="project-item"
				onclick={() => chooseProject('all')}
			>
				<span class="project-icon"><Icon name="grid" /></span>
				<span class="project-name">Todos os projetos</span>
				<span class="count">{tasks.length}</span>
			</button>
			{#each projects as project (project.id)}
				<button
					type="button"
					class:selected={selectedProjectId === project.id}
					aria-pressed={selectedProjectId === project.id}
					class="project-item"
					onclick={() => chooseProject(project.id)}
				>
					<span class="project-icon"><Icon name="folder" /></span>
					<span class="project-name">{project.title}</span>
					<span class="count">{project.inProgressTaskCount}</span>
				</button>
			{/each}
			{#if projects.length === 0}
				<p class="nav-empty">Nenhum projeto disponível.</p>
			{/if}
		</nav>

		<footer class="sidebar-footer">
			<div class="user-card">
				<span class="avatar">{initials(user.nome, user.email)}</span>
				<div class="user-copy">
					<strong>{user.nome || user.email.split('@')[0]}</strong>
					<span>{user.email}</span>
				</div>
			</div>
			<button class="ui-button logout" type="button" onclick={onLogout}>
				<Icon name="logout" /> Sair da conta
			</button>
		</footer>
	</aside>

	<main class="main">
		<header class="main-header">
			<div>
				<h1>
					{#if active}
						Trabalho em andamento
					{:else}
						{greeting()}, {user.nome?.split(' ')[0] || 'dev'}
					{/if}
				</h1>
				<p class="subtitle">
					{#if active?.captureUnavailable}
						O cronômetro continua ativo com as capturas desativadas nesta sessão.
					{:else if active}
						O cronômetro está ativo e as evidências são enviadas automaticamente.
					{:else}
						Escolha uma tarefa atribuída a você em andamento para começar.
					{/if}
				</p>
			</div>
			<button class="ui-button ui-button--icon" type="button" onclick={onRefresh} aria-label="Atualizar dados" title="Atualizar dados">
				<Icon name="refresh" size={18} />
			</button>
		</header>

		{#if active}
			<ActiveWork {active} {now} {stopping} onStop={onStop} />
		{:else}
			<section class="project-overview" aria-label="Projeto selecionado">
				<div>
					<h2>{selectedProject?.title ?? 'Seus trabalhos em andamento'}</h2>
					{#if selectedProject?.description}<p>{selectedProject.description}</p>{/if}
				</div>
				<div class="overview-stats">
					<div>
						<strong>{filteredTasks.length}</strong>
						<span>tarefa{filteredTasks.length === 1 ? '' : 's'}</span>
					</div>
					<div>
						<strong>{projects.length}</strong>
						<span>projeto{projects.length === 1 ? '' : 's'}</span>
					</div>
				</div>
			</section>

			{#if selectedProject}
				<div class="project-role">
					<span class="ui-tag">Seu papel: {roleLabel(selectedProject.role)}</span>
				</div>
			{/if}

			{#if filteredTasks.length === 0}
				<section class="empty-state">
					<span class="empty-icon"><Icon name="clipboard" size={22} /></span>
					<h2>Nada em andamento por aqui</h2>
					<p>
						{#if tasks.length === 0}
							Quando o responsável do projeto atribuir uma tarefa a você e movê-la para
							“Em andamento”, ela aparecerá aqui.
						{:else}
							Este projeto não tem tarefas em andamento atribuídas a você no momento.
						{/if}
					</p>
				</section>
			{:else}
				<div class="task-groups">
					{#each tasksByBoard as [boardId, boardTasks] (boardId)}
						{#if selectedProjectId === 'all'}
							<h2 class="board-heading">{boardTasks[0]?.boardTitle ?? 'Projeto'}</h2>
						{/if}
						<div class="task-list">
							{#each boardTasks as task (task.id)}
								<TaskCard
									{task}
									project={projects.find((project) => project.id === task.boardId) ?? null}
									disabled={startBusy}
									onStart={requestStart}
								/>
							{/each}
						</div>
					{/each}
				</div>
			{/if}
		{/if}
	</main>
</div>

{#if pendingTask}
	<StartWorkDialog
		task={pendingTask}
		busy={startBusy}
		error={startError}
		onConfirm={confirmStart}
		onClose={() => {
			if (!startBusy) pendingTask = null;
		}}
	/>
{/if}

<style>
	.app-shell {
		display: grid;
		grid-template-columns: clamp(14rem, 26vw, 16rem) minmax(0, 1fr);
		height: 100vh;
	}

	.sidebar {
		display: flex;
		min-height: 0;
		flex-direction: column;
		gap: 1.3rem;
		border-right: 1px solid var(--sidebar-border);
		padding: 1.25rem 1rem;
		background: var(--sidebar);
		color: var(--sidebar-foreground);
	}

	.brand,
	.user-card {
		display: flex;
		align-items: center;
		gap: 0.65rem;
	}

	.brand {
		padding: 0 0.35rem;
	}

	.brand div,
	.user-copy {
		display: grid;
		min-width: 0;
	}

	.brand strong {
		color: var(--foreground);
		font: 800 0.95rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.brand span,
	.user-copy span {
		color: var(--muted);
		font-size: 0.6875rem;
	}

	nav {
		display: grid;
		gap: 0.2rem;
		overflow-y: auto;
	}

	.nav-label,
	.board-heading {
		color: var(--muted);
		font-size: 0.6875rem;
		font-weight: 700;
		letter-spacing: 0.08em;
		text-transform: uppercase;
	}

	.nav-label {
		margin: 0 0 0.35rem 0.55rem;
	}

	.project-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		width: 100%;
		min-width: 0;
		border: 1px solid transparent;
		border-radius: var(--app-radius-md);
		padding: 0.45rem 0.55rem;
		background: transparent;
		text-align: left;
		font-size: 0.8125rem;
		transition: background-color 150ms ease, border-color 150ms ease;
	}

	.project-item:hover,
	.project-item.selected {
		background: var(--sidebar-accent);
		color: var(--sidebar-accent-foreground);
	}

	.project-item.selected {
		border-color: var(--border-strong);
		background: var(--accent-soft);
	}

	.project-item:focus-visible {
		outline-offset: -2px;
	}

	.project-icon {
		display: grid;
		width: 1.5rem;
		height: 1.5rem;
		flex: 0 0 auto;
		place-items: center;
		color: var(--accent-text);
	}

	.project-name,
	.user-copy span,
	.user-copy strong {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.project-name {
		flex: 1;
		font-weight: 600;
	}

	.count {
		min-width: 1.25rem;
		border-radius: 999px;
		padding: 0.05rem 0.35rem;
		background: var(--accent-soft);
		color: var(--accent-text);
		text-align: center;
		font-size: 0.6875rem;
		font-weight: 700;
	}

	.nav-empty {
		margin: 0.4rem 0.55rem;
		color: var(--muted);
		font-size: 0.75rem;
	}

	.sidebar-footer {
		display: grid;
		gap: 0.75rem;
		margin-top: auto;
		border-top: 1px solid var(--sidebar-border);
		padding-top: 1rem;
	}

	.avatar {
		display: grid;
		width: 2rem;
		height: 2rem;
		flex: 0 0 auto;
		place-items: center;
		border-radius: 50%;
		background: var(--action-gradient);
		color: var(--primary-foreground);
		font: 700 0.75rem var(--app-font-display);
	}

	.user-copy strong {
		color: var(--foreground);
		font-size: 0.8125rem;
	}

	.logout {
		justify-self: start;
		min-height: 2rem;
		font-size: 0.75rem;
	}

	.logout:hover {
		color: var(--danger);
	}

	.main {
		min-width: 0;
		overflow-y: auto;
		padding: 1.75rem clamp(1rem, 3vw, 2rem) 2.5rem;
		background: radial-gradient(ellipse at top left, var(--accent-soft), transparent 52%) var(--background);
	}

	.main-header {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.75rem;
		margin-bottom: 1.4rem;
	}

	.main-header h1 {
		margin: 0;
		font: 800 clamp(1.4rem, 2.6vw, 1.75rem) var(--app-font-display);
		letter-spacing: -0.04em;
	}

	.main-header > div {
		flex: 1 1 16rem;
	}

	.subtitle {
		margin: 0.35rem 0 0;
		color: var(--muted);
		font-size: 0.8125rem;
	}

	.project-overview {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--app-radius-xl);
		padding: 1rem 1.1rem;
		background: var(--card);
	}

	.project-overview > div {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.project-overview h2 {
		margin: 0;
		font: 800 1.05rem var(--app-font-display);
		letter-spacing: -0.025em;
	}

	.project-overview p {
		max-width: 34rem;
		margin: 0.3rem 0 0;
		color: var(--muted);
		font-size: 0.8125rem;
	}

	.overview-stats {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.overview-stats div {
		display: grid;
		min-width: 4.3rem;
		justify-items: center;
		border-radius: var(--app-radius-md);
		padding: 0.35rem 0.65rem;
		background: var(--surface-soft);
	}

	.overview-stats strong {
		color: var(--foreground);
		font: 800 1rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.overview-stats span {
		color: var(--muted);
		font-size: 0.6875rem;
	}

	.project-role {
		margin: 0.55rem 0 0;
	}

	.task-groups,
	.task-list {
		display: grid;
		gap: 0.65rem;
	}

	.task-groups {
		margin-top: 1rem;
	}

	.board-heading {
		margin: 0.25rem 0 0;
	}

	.empty-state {
		display: grid;
		justify-items: center;
		gap: 0.4rem;
		margin-top: 1.25rem;
		border: 1px dashed var(--border-strong);
		border-radius: var(--app-radius-xl);
		padding: 2.5rem 1rem;
		text-align: center;
	}

	.empty-icon {
		display: grid;
		width: 2.65rem;
		height: 2.65rem;
		place-items: center;
		border-radius: var(--app-radius-lg);
		background: var(--accent-soft);
		color: var(--accent-text);
	}

	.empty-state h2 {
		margin: 0.35rem 0 0;
		font: 700 1.05rem var(--app-font-display);
	}

	.empty-state p {
		max-width: 29rem;
		margin: 0;
		color: var(--muted);
		font-size: 0.8125rem;
	}

	@media (max-width: 700px) {
		.app-shell {
			grid-template-columns: 1fr;
			height: auto;
		}

		.sidebar {
			border-right: 0;
			border-bottom: 1px solid var(--sidebar-border);
		}

		nav {
			max-height: 12rem;
		}
	}
</style>
