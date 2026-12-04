<script lang="ts">
	import type { Project, Task } from '../types';
	import { formatDueDate, priorityLabel } from '../format';
	import Icon from './Icon.svelte';

	let {
		task,
		project,
		disabled = false,
		onStart
	}: {
		task: Task;
		project: Project | null;
		disabled?: boolean;
		onStart: (task: Task) => void;
	} = $props();

	let dueDate = $derived(formatDueDate(task.dueDate));
</script>

<article class="task-card priority {task.priority}">
	<div class="content">
		<header>
			<div class="meta">
				<span class="project">{project?.title ?? task.boardTitle}</span>
				<span aria-hidden="true">/</span>
				<span>{task.columnName}</span>
			</div>
			<h3>{task.title}</h3>
		</header>

		{#if task.description}
			<p class="description">{task.description}</p>
		{/if}

		<footer>
			<div class="tags">
				<span class="ui-tag"><Icon name="flag" size={14} /> {priorityLabel(task.priority)}</span>
				{#if dueDate}
					<span class="ui-tag due"><Icon name="calendar" size={14} /> {dueDate}</span>
				{/if}
			</div>
			<button class="ui-button" type="button" disabled={disabled} onclick={() => onStart(task)}>
				Iniciar trabalho <Icon name="arrow" />
			</button>
		</footer>
	</div>
</article>

<style>
	.task-card {
		border: 1px solid var(--border);
		border-inline-start: 3px solid var(--tag-color, var(--border));
		border-radius: var(--app-radius-lg);
		background: var(--card);
		transition: border-color 150ms ease;
	}

	.task-card:hover,
	.task-card:focus-within {
		border-block-color: var(--border-strong);
		border-inline-end-color: var(--border-strong);
	}

	.content {
		display: grid;
		gap: 0.55rem;
		padding: 1rem 1.1rem;
		overflow-wrap: anywhere;
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.35rem;
		color: var(--muted);
		font-size: 0.75rem;
		font-weight: 600;
	}

	.meta .project {
		color: var(--accent-text);
	}

	h3 {
		margin: 0.12rem 0 0;
		font: 700 1rem var(--app-font-display);
		letter-spacing: -0.025em;
	}

	.description {
		display: -webkit-box;
		overflow: hidden;
		margin: 0;
		color: var(--muted);
		font-size: 0.8125rem;
		line-height: 1.5;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
		line-clamp: 2;
	}

	footer {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		padding-top: 0.3rem;
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.due {
		--tag-color: var(--muted);
	}

	button {
		min-height: 2.125rem;
		margin-inline-start: auto;
		color: var(--accent-text);
		font-size: 0.8125rem;
	}
</style>
