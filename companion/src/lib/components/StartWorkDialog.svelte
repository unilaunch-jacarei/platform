<script lang="ts">
	import type { Task } from '../types';
	import { formatDueDate, priorityLabel } from '../format';
	import Icon from './Icon.svelte';

	let {
		task,
		busy = false,
		error = null,
		onConfirm,
		onClose
	}: {
		task: Task;
		busy?: boolean;
		error?: string | null;
		onConfirm: () => void;
		onClose: () => void;
	} = $props();

	let consented = $state(false);
	let dueDate = $derived(formatDueDate(task.dueDate));
</script>

<button class="ui-backdrop" type="button" aria-label="Cancelar início do trabalho" onclick={onClose}></button>
<dialog open class="ui-dialog" aria-labelledby="start-title">
	<header class="ui-dialog-header">
		<div>
			<h2 id="start-title">Trabalhar em “{task.title}”</h2>
			<p>{task.boardTitle} · {task.columnName}</p>
		</div>
		<button class="ui-button ui-button--icon" type="button" aria-label="Fechar" onclick={onClose} disabled={busy}>
			<Icon name="close" />
		</button>
	</header>

	<div class="task-preview">
		<div>
			<span class="ui-tag priority {task.priority}">
				<Icon name="flag" size={14} /> {priorityLabel(task.priority)}
			</span>
			{#if dueDate}
				<span class="ui-tag"><Icon name="calendar" size={14} /> {dueDate}</span>
			{/if}
		</div>
		{#if task.description}
			<p>{task.description}</p>
		{/if}
	</div>

	<section class="capture-policy" aria-label="Política de captura de tela">
		<h3><Icon name="capture" /> Captura de tela durante o trabalho</h3>
		<p>
			Enquanto o trabalho estiver em andamento, o Companion captura a <strong>tela principal</strong>
			em intervalos aleatórios de <strong>2 a 5 minutos</strong> e envia as imagens ao Platform.
		</p>
		<ul>
			<li>O cronômetro começa assim que você confirmar.</li>
			<li>As capturas só acontecem com um trabalho ativo.</li>
			<li>As imagens são criptografadas e restritas ao projeto.</li>
		</ul>
	</section>

	<label class="consent">
		<input type="checkbox" bind:checked={consented} />
		<span>Entendo e autorizo a captura periódica da minha tela durante este trabalho.</span>
	</label>

	{#if error}
		<p class="ui-alert" role="alert">{error}</p>
	{/if}

	<footer class="ui-dialog-actions">
		<button class="ui-button" type="button" onclick={onClose} disabled={busy}>Cancelar</button>
		<button class="ui-button ui-button--primary" type="button" onclick={onConfirm} disabled={!consented || busy}>
			{busy ? 'Iniciando…' : 'Iniciar trabalho'}
		</button>
	</footer>
</dialog>

<style>
	.task-preview {
		margin-bottom: 1rem;
		border: 1px solid var(--border);
		border-radius: var(--app-radius-md);
		padding: 0.8rem;
		background: var(--input-background);
	}

	.task-preview > div {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
	}

	.task-preview p {
		margin: 0.6rem 0 0;
		color: var(--muted);
	}

	.capture-policy {
		border: 1px solid var(--border-strong);
		border-radius: var(--app-radius-md);
		padding: 0.85rem;
		background: var(--accent-soft);
	}

	.capture-policy h3 {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin: 0 0 0.4rem;
		color: var(--accent-text);
		font: 700 0.875rem var(--app-font-display);
	}

	.capture-policy p {
		margin: 0 0 0.55rem;
		color: var(--secondary-foreground);
	}

	.capture-policy ul {
		display: grid;
		gap: 0.25rem;
		margin: 0;
		padding-left: 1rem;
		color: var(--muted);
		font-size: 0.8125rem;
	}

	.consent {
		display: flex;
		align-items: flex-start;
		gap: 0.55rem;
		margin-top: 1rem;
		cursor: pointer;
	}

	.consent input {
		width: 1rem;
		height: 1rem;
		flex-shrink: 0;
		margin-top: 0.1rem;
		accent-color: var(--primary);
	}
</style>
