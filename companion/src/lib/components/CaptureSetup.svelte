<script lang="ts">
	import BrandIcon from '@unilaunch/ui/BrandIcon.svelte';
	import type { User } from '../types';
	import Icon from './Icon.svelte';

	let {
		user,
		busy = false,
		error = null,
		onVerify,
		onLogout
	}: {
		user: User;
		busy?: boolean;
		error?: string | null;
		onVerify: () => void;
		onLogout: () => void;
	} = $props();

	let displayName = $derived(user.nome?.split(' ')[0] || user.email.split('@')[0]);
</script>

<main class="setup-page">
	<header class="brand">
		<BrandIcon />
		<h1>UniLaunch</h1>
		<p>Platform Companion</p>
	</header>

	<section class="form-card" aria-labelledby="setup-title">
		<header class="form-header">
			<h2 id="setup-title">Permissão de captura de tela</h2>
			<p>Olá, {displayName}. Antes de começar, verifique se o Companion pode capturar sua tela.</p>
		</header>

		<section class="capture-policy" aria-label="Política de captura de tela">
			<h3><Icon name="capture" /> Como a captura funciona</h3>
			<ul>
				<li>Enquanto houver um trabalho ativo, a tela principal é capturada em intervalos aleatórios de 2 a 5 minutos.</li>
				<li>As capturas são criptografadas e visíveis apenas para integrantes do projeto.</li>
				<li>O teste de permissão faz uma captura única que não é enviada nem salva.</li>
			</ul>
		</section>

		{#if error}
			<div class="ui-alert setup-alert" role="alert">
				<p>{error}</p>
				<p class="setup-hint">
					Verifique as permissões de gravação de tela do sistema e tente novamente. No macOS,
					autorize em Ajustes do Sistema &gt; Privacidade e Segurança &gt; Gravação de Tela e
					reabra o Companion se necessário. No Linux com Wayland, mantenha esta janela em foco
					até concluir a autorização.
				</p>
			</div>
		{/if}

		<div class="setup-actions">
			<button class="ui-button ui-button--primary verify" type="button" onclick={onVerify} disabled={busy}>
				{busy ? 'Testando captura…' : 'Permitir captura de tela'}
				{#if !busy}<Icon name="arrow" />{/if}
			</button>
			<button class="logout" type="button" onclick={onLogout} disabled={busy}>
				Sair da conta
			</button>
		</div>
	</section>
</main>

<style>
	.setup-page {
		display: flex;
		min-height: 100vh;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 1.5rem;
		padding: 1.5rem 1rem;
		background: radial-gradient(ellipse at 50% 14%, var(--accent-soft), transparent 58%);
	}

	.brand {
		display: grid;
		justify-items: center;
		gap: 0.2rem;
		text-align: center;
	}

	.brand h1 {
		margin: 0.55rem 0 0;
		font: 700 1.875rem/1.15 var(--app-font-display);
		letter-spacing: -0.04em;
	}

	.brand p,
	.form-header p {
		margin: 0;
		color: var(--muted);
	}

	.form-card {
		width: min(28rem, 100%);
		border: 1px solid var(--border);
		border-radius: var(--app-radius-xl);
		padding: clamp(1.25rem, 4vw, 2rem);
		background: var(--card);
		box-shadow: var(--app-shadow-card);
	}

	.form-header {
		margin-bottom: 1rem;
	}

	.form-header h2 {
		margin: 0 0 0.25rem;
		font: 700 1.25rem var(--app-font-display);
	}

	.form-header p {
		font-size: 0.8125rem;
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
		margin: 0 0 0.45rem;
		color: var(--accent-text);
		font: 700 0.875rem var(--app-font-display);
	}

	.capture-policy ul {
		display: grid;
		gap: 0.3rem;
		margin: 0;
		padding-left: 1rem;
		color: var(--secondary-foreground);
		font-size: 0.8125rem;
	}

	.setup-alert {
		margin-top: 1rem;
	}

	.setup-alert p {
		margin: 0;
	}

	.setup-hint {
		margin-top: 0.35rem !important;
		font-size: 0.75rem;
		opacity: 0.9;
	}

	.setup-actions {
		display: grid;
		gap: 0.6rem;
		margin-top: 1.1rem;
		justify-items: center;
	}

	.verify {
		width: 100%;
		min-height: 2.75rem;
	}

	.logout {
		border: 0;
		padding: 0.15rem 0.25rem;
		background: transparent;
		color: var(--muted);
		font-size: 0.75rem;
		font-weight: 600;
		text-underline-offset: 0.18em;
	}

	.logout:hover:not(:disabled) {
		color: var(--foreground);
		text-decoration: underline;
	}
</style>
