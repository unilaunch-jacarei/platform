<script lang="ts">
	import type { ActiveSessionView } from '../types';
	import { formatDateTime, formatElapsed } from '../format';
	import Icon from './Icon.svelte';

	let {
		active,
		now,
		stopping = false,
		onStop
	}: {
		active: ActiveSessionView;
		now: number;
		stopping?: boolean;
		onStop: () => void;
	} = $props();

	let elapsed = $derived(formatElapsed(active.session.startedAt, now));
</script>

<section class="active-work" aria-labelledby="active-title">
	<header class="status-bar">
		<div class="capture-status">
			<span class="ui-tag capture-tag" class:unavailable={active.captureUnavailable}>
				<Icon name={active.captureUnavailable ? 'alert' : 'capture'} size={14} />
				{active.captureUnavailable ? 'Captura desativada' : 'Captura ativa'}
			</span>
			{#if !active.captureUnavailable}
				<span>Intervalos aleatórios de 2 a 5 min</span>
			{/if}
		</div>
		<div class="session-actions">
			<span>Iniciado às {formatDateTime(active.session.startedAt)}</span>
			<button class="ui-button ui-button--danger" type="button" onclick={onStop} disabled={stopping}>
				<Icon name="stop" />
				{stopping ? 'Encerrando…' : 'Encerrar trabalho'}
			</button>
		</div>
	</header>

	<div class="hero">
		<div>
			<h2 id="active-title">{active.session.taskTitle ?? 'Tarefa'}</h2>
			<p class="project">{active.session.boardTitle ?? 'Projeto'}</p>
		</div>
		<div class="timer" aria-label={`Tempo decorrido: ${elapsed}`}>
			<span class="timer-label">Tempo decorrido</span>
			<strong>{elapsed}</strong>
		</div>
	</div>

	<div class="metrics">
		<article>
			<span>Capturas enviadas</span>
			<strong>{active.uploadedCount}</strong>
			<small>nesta sessão</small>
		</article>
		<article>
			<span>Última captura</span>
			<strong>
				{#if active.lastCaptureAt}
					{formatDateTime(active.lastCaptureAt)}
				{:else}
					Nenhuma
				{/if}
			</strong>
			<small>
				{#if active.lastCaptureAt}
					evidência recebida pelo servidor
				{:else}
					nesta sessão
				{/if}
			</small>
		</article>
	</div>

	{#if active.lastCaptureError}
		<div class="ui-alert ui-alert--warning warning" role="alert">
			<Icon name="alert" />
			<div>
				<strong>
					{active.captureUnavailable
						? 'Capturas desativadas nesta sessão'
						: 'Falha na captura de tela'}
				</strong>
				<p>{active.lastCaptureError}</p>
				{#if active.captureUnavailable}
					<p>O tempo continua sendo contabilizado. Encerre e inicie novamente após ajustar a permissão de captura.</p>
				{/if}
			</div>
		</div>
	{/if}

	<footer class="policy">
		<p>
			O tempo é contabilizado no servidor. Se o aplicativo fechar inesperadamente, a sessão
			é encerrada no último heartbeat.
		</p>
		<p>
			As capturas são criptografadas em repouso e acessíveis apenas a integrantes do projeto.
		</p>
	</footer>
</section>

<style>
	.active-work {
		display: grid;
		gap: 1.25rem;
		border: 1px solid var(--border-strong);
		border-radius: var(--app-radius-xl);
		padding: clamp(1rem, 3vw, 1.5rem);
		background: linear-gradient(150deg, var(--accent-soft), transparent 55%), var(--card);
		box-shadow: var(--app-shadow-card);
	}

	.status-bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 0.6rem;
		border-bottom: 1px solid var(--border);
		padding-bottom: 0.8rem;
		color: var(--muted);
		font-size: 0.75rem;
	}

	.capture-status,
	.session-actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
	}

	.session-actions {
		gap: 0.75rem;
	}

	.session-actions button {
		min-height: 2rem;
		font-size: 0.75rem;
	}

	.capture-tag {
		--tag-color: var(--danger);
	}

	.capture-tag.unavailable {
		--tag-color: var(--warning);
	}

	.hero {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 1.25rem;
	}

	.hero > div:first-child {
		flex: 1 1 16rem;
		min-width: 0;
		overflow-wrap: anywhere;
	}

	h2 {
		margin: 0;
		font: 800 clamp(1.4rem, 2.8vw, 2rem)/1.15 var(--app-font-display);
		letter-spacing: -0.035em;
	}

	.project {
		margin: 0.3rem 0 0;
		color: var(--muted);
	}

	.timer {
		display: grid;
		gap: 0.1rem;
		text-align: right;
	}

	.timer-label {
		color: var(--muted);
		font-size: 0.8125rem;
		font-weight: 600;
	}

	.timer strong {
		color: var(--foreground);
		font: 800 clamp(2.1rem, 5vw, 3.2rem)/1.1 var(--app-font-display);
		font-variant-numeric: tabular-nums;
		letter-spacing: -0.035em;
	}

	.metrics {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 0.65rem;
	}

	.metrics article {
		display: grid;
		gap: 0.12rem;
		border: 1px solid var(--border);
		border-radius: var(--app-radius-md);
		padding: 0.75rem 0.85rem;
		background: var(--input-background);
		overflow-wrap: anywhere;
	}

	.metrics span {
		color: var(--muted);
		font-size: 0.75rem;
		font-weight: 600;
	}

	.metrics strong {
		font: 700 1.0625rem var(--app-font-display);
		font-variant-numeric: tabular-nums;
	}

	.metrics small,
	.policy p {
		color: var(--muted);
		font-size: 0.75rem;
	}

	.warning {
		display: flex;
		align-items: flex-start;
		gap: 0.6rem;
	}

	.warning p {
		margin: 0.12rem 0 0;
		color: var(--secondary-foreground);
	}

	.policy {
		border-top: 1px solid var(--border);
		padding-top: 0.9rem;
	}

	.policy p {
		margin: 0;
	}

	.policy p + p {
		margin-top: 0.25rem;
	}

	@media (max-width: 700px) {
		.metrics {
			grid-template-columns: 1fr;
		}

		.timer {
			text-align: left;
		}
	}
</style>
