<script lang="ts">
	import { onMount } from 'svelte';
	import type { HomePriority } from '#lib/boards.ts';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	import { fetchTaskDetail } from '#lib/task-api.ts';
	import { formatTaskDate, formatTaskDateTime, type TaskDetail } from '#lib/task-detail.ts';

	let { taskId, onClose }: { taskId: string; onClose: () => void } = $props();

	const priorityLabels: Record<HomePriority, string> = {
		low: 'Baixa',
		medium: 'Média',
		high: 'Alta',
		urgent: 'Urgente'
	};

	let dialog = $state<HTMLDialogElement | null>(null);
	let status = $state<'loading' | 'ready' | 'error'>('loading');
	let detail = $state<TaskDetail | null>(null);

	let assigneeName = $derived(
		detail?.assignee
			? authorDisplayName({
					id: detail.assignee.id,
					nome: detail.assignee.nome ?? '',
					email: detail.assignee.email
				})
			: null
	);
	let assigneeInitial = $derived(
		detail?.assignee
			? authorInitial({
					id: detail.assignee.id,
					nome: detail.assignee.nome ?? '',
					email: detail.assignee.email
				})
			: '?'
	);

	function showModal(element: HTMLDialogElement) {
		element.showModal();
	}

	async function load() {
		status = 'loading';
		const result = await fetchTaskDetail(taskId);
		detail = result;
		status = result ? 'ready' : 'error';
	}

	function close() {
		dialog?.close();
	}

	function closeFromBackdrop(event: MouseEvent) {
		if (event.target === dialog) close();
	}

	onMount(() => {
		void load();
	});
</script>

<dialog
	bind:this={dialog}
	use:showModal
	class="task-drawer"
	aria-labelledby="task-drawer-heading"
	aria-busy={status === 'loading'}
	onclick={closeFromBackdrop}
	onclose={onClose}
>
	<div class="drawer-surface status-{detail?.column.status ?? 'unknown'}">
		<header class="drawer-bar">
			<button
				type="button"
				class="drawer-close"
				aria-label="Fechar detalhe da tarefa"
				onclick={close}
			>
				×
			</button>
		</header>

		<div class="drawer-content">
			<h2 id="task-drawer-heading">
				{status === 'ready' && detail ? detail.title : 'Detalhe da tarefa'}
			</h2>

			{#if status === 'loading'}
				<div class="drawer-loading" aria-hidden="true">
					<span class="skeleton short"></span>
					<span class="skeleton"></span>
					<span class="skeleton"></span>
					<span class="skeleton medium"></span>
				</div>
				<p class="drawer-status" role="status">Carregando o detalhe da tarefa…</p>
			{:else if status === 'error'}
				<div class="drawer-error" role="alert">
					<p>
						Não foi possível carregar o detalhe desta tarefa. A tarefa pode ter sido removida ou o
						acesso ao quadro mudou.
					</p>
					<button type="button" onclick={load}>Tentar novamente</button>
				</div>
			{:else if detail}
				<p class="sr-only" role="status">Detalhe da tarefa carregado.</p>

				<p class="column-chip {detail.column.status}">
					<span class="sr-only">Coluna:</span>
					<i aria-hidden="true"></i>{detail.column.name}
				</p>

				<p class="drawer-description" class:empty={!detail.description}>
					{detail.description ?? 'Esta tarefa ainda não tem descrição.'}
				</p>

				<dl class="drawer-fields">
					<div>
						<dt>Responsável</dt>
						<dd>
							{#if assigneeName}
								<span class="assignee">
									<span class="assignee-initial" aria-hidden="true">{assigneeInitial}</span>
									{assigneeName}
								</span>
							{:else}
								<span class="unset">Sem responsável</span>
							{/if}
						</dd>
					</div>
					<div>
						<dt>Prioridade</dt>
						<dd>
							<span class="priority {detail.priority}">
								⚑ {priorityLabels[detail.priority]}
							</span>
						</dd>
					</div>
					<div>
						<dt>Prazo</dt>
						<dd>
							{formatTaskDate(detail.due_date) ?? 'Sem prazo'}
						</dd>
					</div>
					<div>
						<dt>Conclusão</dt>
						<dd>
							{formatTaskDateTime(detail.completed_at) ?? 'Em aberto'}
						</dd>
					</div>
				</dl>

				<footer class="drawer-dates">
					<span>Criada em {formatTaskDate(detail.created_at) ?? 'data desconhecida'}</span>
					<span>Atualizada em {formatTaskDate(detail.updated_at) ?? 'data desconhecida'}</span>
				</footer>
			{/if}
		</div>
	</div>
</dialog>

<style>
	.task-drawer {
		position: fixed;
		z-index: 30;
		inset: 0 0 0 auto;
		width: min(34rem, 100vw);
		max-width: 100vw;
		height: 100dvh;
		max-height: 100dvh;
		margin: 0;
		padding: 0;
		border: 0;
		overflow: hidden;
		background: var(--card);
		color: var(--foreground);
		box-shadow: -30px 0 70px rgba(0, 0, 0, 0.45);
		animation: drawer-in 0.22s ease-out;
	}

	.task-drawer::backdrop {
		background: rgba(2, 3, 11, 0.62);
		backdrop-filter: blur(2px);
	}

	.drawer-surface {
		display: flex;
		height: 100%;
		box-sizing: border-box;
		flex-direction: column;
		overflow-y: auto;
		border-left: 3px solid var(--border-strong);
		background: var(--card);
	}

	.drawer-surface.status-backlog {
		border-left-color: var(--muted-foreground);
	}

	.drawer-surface.status-in_progress {
		border-left-color: var(--primary);
	}

	.drawer-surface.status-review {
		border-left-color: var(--yellow);
	}

	.drawer-surface.status-done {
		border-left-color: var(--green);
	}

	.drawer-bar {
		position: sticky;
		top: 0;
		z-index: 1;
		display: flex;
		justify-content: flex-end;
		padding: 0.9rem 1.1rem 0.4rem;
		background: var(--card);
	}

	.drawer-close {
		display: grid;
		width: 2.1rem;
		height: 2.1rem;
		place-items: center;
		border: 0;
		border-radius: 50%;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 1.5rem;
		line-height: 1;
	}

	.drawer-close:hover {
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.drawer-close:focus-visible,
	.drawer-error button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.drawer-content {
		padding: 0 2rem 2.25rem;
	}

	.drawer-content h2 {
		margin: 0.55rem 0 0;
		color: var(--foreground);
		font: 700 clamp(1.3rem, 2vw, 1.5rem) var(--app-font-display);
		letter-spacing: -0.035em;
		line-height: 1.22;
		overflow-wrap: anywhere;
	}

	.column-chip {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		margin: 0;
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.25rem 0.65rem 0.25rem 0.55rem;
		background: var(--surface-soft);
		font: 600 0.72rem var(--app-font-display);
	}

	.column-chip i {
		width: 0.5rem;
		height: 0.5rem;
		border-radius: 50%;
		background: currentColor;
	}

	.column-chip.backlog {
		color: var(--muted-foreground);
	}

	.column-chip.in_progress {
		color: var(--primary-text);
	}

	.column-chip.review {
		color: var(--yellow);
	}

	.column-chip.done {
		color: var(--green);
	}

	.drawer-description {
		margin: 1.1rem 0 0;
		color: var(--foreground);
		font: 400 0.9rem/1.65 var(--app-font-body);
		white-space: pre-wrap;
		overflow-wrap: anywhere;
	}

	.drawer-description.empty {
		color: var(--muted-foreground);
	}

	.drawer-fields {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 1.15rem 1.4rem;
		margin: 1.6rem 0 0;
		padding: 1.35rem 0 0;
		border-top: 1px solid var(--border);
	}

	.drawer-fields dt {
		color: var(--muted-foreground);
		font: 600 0.72rem var(--app-font-display);
	}

	.drawer-fields dd {
		margin: 0.3rem 0 0;
		color: var(--foreground);
		font-size: 0.85rem;
	}

	.assignee {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
	}

	.assignee-initial {
		display: grid;
		width: 1.6rem;
		height: 1.6rem;
		place-items: center;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.7rem var(--app-font-display);
	}

	.unset {
		color: var(--muted-foreground);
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
		color: var(--primary-text);
	}

	.drawer-dates {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem 1.1rem;
		margin-top: 1.6rem;
		padding-top: 1rem;
		border-top: 1px solid var(--surface-soft);
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.drawer-loading {
		display: grid;
		gap: 0.7rem;
		margin-top: 1.4rem;
	}

	.skeleton {
		display: block;
		width: 100%;
		height: 0.8rem;
		border-radius: 0.4rem;
		background: var(--surface-soft);
		animation: skeleton-pulse 1.4s ease-in-out infinite;
	}

	.skeleton.short {
		width: 35%;
	}

	.skeleton.medium {
		width: 65%;
	}

	.drawer-status {
		margin: 1rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.drawer-error {
		display: grid;
		gap: 0.9rem;
		margin-top: 1.4rem;
		justify-items: start;
	}

	.drawer-error p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.88rem;
	}

	.drawer-error button {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.55rem 0.95rem;
		background: var(--surface-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 700 0.8rem var(--app-font-display);
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	@keyframes drawer-in {
		from {
			transform: translateX(2.5rem);
			opacity: 0;
		}
		to {
			transform: none;
			opacity: 1;
		}
	}

	@keyframes skeleton-pulse {
		50% {
			opacity: 0.45;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.task-drawer,
		.skeleton {
			animation: none;
		}
	}

	@media (max-width: 780px) {
		.task-drawer {
			inset: 0;
			width: 100vw;
		}

		.drawer-bar {
			padding: 0.7rem 0.85rem 0.35rem;
		}

		.drawer-content {
			padding: 0 1.25rem 1.75rem;
		}

		.drawer-fields {
			gap: 1rem;
		}
	}
</style>
