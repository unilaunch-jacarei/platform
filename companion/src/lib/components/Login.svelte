<script lang="ts">
	import BrandIcon from '../../../../frontend/src/lib/components/atoms/BrandIcon/BrandIcon.svelte';
	import { normalizeError } from '../api';
	import Icon from './Icon.svelte';

	let {
		initialPlatformUrl,
		initialError = null,
		onSubmit,
		onRetry
	}: {
		initialPlatformUrl: string;
		initialError?: string | null;
		onSubmit: (payload: {
			email: string;
			password: string;
			platformUrl: string;
		}) => Promise<void>;
		onRetry?: () => void;
	} = $props();

	let email = $state('');
	let password = $state('');
	let platformUrl = $state<string | null>(null);
	let showConnection = $state(true);
	let busy = $state(false);
	let submitError = $state<string | null>(null);
	let error = $derived(submitError ?? initialError);

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		submitError = null;
		if (!email.trim() || !password) {
			submitError = 'Informe seu e-mail e sua senha.';
			return;
		}

		busy = true;
		try {
			await onSubmit({
				email: email.trim(),
				password,
				platformUrl: (platformUrl ?? initialPlatformUrl).trim()
			});
		} catch (caught) {
			submitError = normalizeError(caught).message;
		} finally {
			busy = false;
		}
	}
</script>

<main class="login-page">
	<header class="brand">
		<BrandIcon />
		<h1>UniLaunch</h1>
		<p>Platform Companion</p>
	</header>

	<section class="form-card" aria-labelledby="login-title">
		<header class="form-header">
			<h2 id="login-title">Bem-vindo de volta</h2>
			<p>Acesse sua conta do Platform para continuar.</p>
		</header>

		{#if error}
			<div class="ui-alert login-alert" role="alert">
				<p>{error}</p>
				{#if onRetry}
					<button type="button" onclick={onRetry}>Tentar novamente</button>
				{/if}
			</div>
		{/if}

		<form onsubmit={submit}>
			<label class="ui-field">
				<span>E-mail</span>
				<input
					class="ui-control"
					type="email"
					autocomplete="username"
					bind:value={email}
					placeholder="seu@email.com"
					required
				/>
			</label>
			<label class="ui-field">
				<span>Senha</span>
				<input
					class="ui-control"
					type="password"
					autocomplete="current-password"
					bind:value={password}
					placeholder="••••••••"
					required
				/>
			</label>

			<button
				class="server-toggle"
				type="button"
				aria-expanded={showConnection}
				aria-controls="login-server"
				onclick={() => (showConnection = !showConnection)}
			>
				<Icon name="settings" />
				{showConnection ? 'Ocultar servidor' : 'Configurar servidor'}
			</button>

			<div id="login-server" hidden={!showConnection}>
				<label class="ui-field">
					<span>Endereço do Platform</span>
					<input
						class="ui-control"
						type="url"
						value={platformUrl ?? initialPlatformUrl}
						oninput={(event) => (platformUrl = event.currentTarget.value)}
						placeholder="https://platform.exemplo.com"
						spellcheck="false"
						required
						disabled={!showConnection}
					/>
					<small>Use HTTPS fora do localhost.</small>
				</label>
			</div>

			<button class="ui-button ui-button--primary submit" type="submit" disabled={busy}>
				{busy ? 'Entrando…' : 'Entrar'}
				{#if !busy}<Icon name="arrow" />{/if}
			</button>
		</form>

		<p class="privacy-note">
			Durante o trabalho, sua tela principal será capturada em intervalos aleatórios de 2 a 5 minutos.
			As imagens ficam criptografadas no servidor e visíveis apenas para integrantes do projeto.
		</p>
	</section>
</main>

<style>
	.login-page {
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
	.form-header p,
	small,
	.privacy-note {
		margin: 0;
		color: var(--muted);
	}

	.form-card {
		width: min(25rem, 100%);
		border: 1px solid var(--border);
		border-radius: var(--app-radius-xl);
		padding: clamp(1.25rem, 4vw, 2rem);
		background: var(--card);
		box-shadow: var(--app-shadow-card);
	}

	.form-header {
		margin-bottom: 1.25rem;
	}

	.form-header h2 {
		margin: 0 0 0.25rem;
		font: 700 1.25rem var(--app-font-display);
	}

	.form-header p {
		font-size: 0.8125rem;
	}

	form {
		display: grid;
		gap: 0.75rem;
	}

	.server-toggle,
	.login-alert button {
		justify-self: start;
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		border: 0;
		padding: 0;
		background: transparent;
		color: var(--accent-text);
		font-size: 0.75rem;
		font-weight: 600;
		text-underline-offset: 0.18em;
	}

	.server-toggle:hover,
	.login-alert button:hover {
		text-decoration: underline;
	}

	small {
		font-size: 0.6875rem;
		font-weight: 400;
	}

	.submit {
		min-height: 2.75rem;
		margin-top: 0.125rem;
	}

	.login-alert {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem 0.75rem;
		margin-bottom: 0.9rem;
	}

	.login-alert p {
		margin: 0;
	}

	.privacy-note {
		margin-top: 1rem;
		border-top: 1px solid var(--border);
		padding-top: 0.8rem;
		font-size: 0.75rem;
	}
</style>
