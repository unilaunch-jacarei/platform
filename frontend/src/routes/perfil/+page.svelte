<script lang="ts">
	import { page } from '$app/state';
	import type { PageData } from './$types';
	import Card from '#lib/components/layouts/Card/Card.svelte';
	import Typography from '#lib/components/atoms/Typography/Typography.svelte';
	import PresencaSelector from '#lib/components/social/PresencaSelector/PresencaSelector.svelte';
	import Avatar from '#lib/components/social/Avatar/Avatar.svelte';
	import SeguirConexao from '#lib/components/social/SeguirConexao/SeguirConexao.svelte';
	import { papelContaDescricao, papelContaLabel } from '#lib/papel-conta.ts';
	import { buildConexoesSeccoes } from '#lib/conexoes.ts';

	let { data, form }: { data: PageData; form: { message?: string; error?: string } | null } =
		$props();
	let pathname = $derived(page.url.pathname);
	// Seguindo / Seguidores / Colegas de Projeto, cada um com o estado de seguir.
	let secoesConexoes = $derived(
		data.conexoes ? buildConexoesSeccoes(data.conexoes) : null
	);
	let totalConexoes = $derived(
		secoesConexoes ? new Set(secoesConexoes.flatMap((secao) => secao.usuarios.map((u) => u.id))).size : 0
	);
</script>

<svelte:head>
	<title>Currículo Vivo | UniLaunch</title>
	<meta name="description" content="Seu Currículo Vivo na UniLaunch." />
</svelte:head>

<main class="perfil-page reading-column">
	<header class="perfil-header">
		<Typography variant="kicker">Currículo Vivo</Typography>
		<h1 class="perfil-title">{data.usuario?.nome || 'Participante'}</h1>
	</header>

	{#if data.unavailable}
		<Card class="perfil-card max-w-none">
			<Typography variant="subtitle">Não foi possível carregar</Typography>
			<Typography variant="caption">
				O serviço está indisponível no momento. Tente novamente em instantes.
			</Typography>
		</Card>
	{:else if !data.usuario}
		<Card class="perfil-card max-w-none">
			<Typography variant="subtitle">Dados indisponíveis</Typography>
			<Typography variant="caption">Não foi possível carregar seu Currículo Vivo.</Typography>
		</Card>
	{:else}
		<Card class="perfil-card max-w-none">
			<div class="flex flex-col gap-4">
				<div class="flex flex-col gap-1">
					<Typography variant="caption">Papel de conta</Typography>
					<span
						class="inline-flex w-fit items-center rounded-full border border-border bg-primary/10 px-3 py-1 text-sm font-semibold text-foreground"
					>
						{papelContaLabel(data.usuario.papel_conta)}
					</span>
					<Typography variant="caption">
						{papelContaDescricao(data.usuario.papel_conta)}
					</Typography>
				</div>

				<dl class="flex flex-col gap-3">
					<div class="flex flex-col gap-0.5">
						<dt class="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
							E-mail
						</dt>
						<dd class="text-sm text-foreground">{data.usuario.email}</dd>
					</div>
				</dl>

				<div class="flex flex-col gap-2 border-t border-border pt-4">
					<Typography variant="caption">Presença</Typography>
					<PresencaSelector activePonto={data.activePonto} {pathname} variant="full" />
				</div>
			</div>
		</Card>

		<Card class="perfil-card max-w-none">
			<div class="flex flex-col gap-4">
				<div class="flex flex-col gap-1">
					<Typography variant="caption">Conexões</Typography>
					<Typography variant="caption">
						Conexões assimétricas: seguir é imediato, sem pedido de aprovação.
					</Typography>
				</div>

				{#if form?.error}
					<p class="conexao-feedback error" role="alert">{form.error}</p>
				{:else if form?.message}
					<p class="conexao-feedback success" role="status">{form.message}</p>
				{/if}

				{#if !secoesConexoes}
					<Typography variant="caption">
						Não foi possível carregar suas Conexões agora. Tente novamente em instantes.
					</Typography>
				{:else if totalConexoes === 0}
					<Typography variant="caption">
						Você ainda não tem Conexões. Siga colegas de Projeto para acompanhá-los no
						Início e no Currículo Vivo.
					</Typography>
				{:else}
					{#each secoesConexoes as secao (secao.key)}
						<section class="flex flex-col gap-2" aria-labelledby={`conexoes-${secao.key}`}>
							<h2
								id={`conexoes-${secao.key}`}
								class="text-xs font-semibold uppercase tracking-wide text-muted-foreground"
							>
								{secao.label}
								<span class="conexao-count">({secao.usuarios.length})</span>
							</h2>
							{#if secao.usuarios.length === 0}
								<Typography variant="caption">Ninguém aqui ainda.</Typography>
							{:else}
								<ul class="flex flex-col gap-2">
									{#each secao.usuarios as usuario (usuario.id)}
										<li class="conexao-item">
											<Avatar name={usuario.label} size="sm" />
											<span class="conexao-nome">{usuario.label}</span>
											{#if usuario.colega}
												<span class="conexao-selo">Colega de Projeto</span>
											{/if}
											{#if usuario.meSegue}
												<span class="conexao-selo">Segue você</span>
											{/if}
											<SeguirConexao
												usuarioId={usuario.id}
												seguindo={usuario.seguindo}
												nome={usuario.label}
											/>
										</li>
									{/each}
								</ul>
							{/if}
						</section>
					{/each}
				{/if}
			</div>
		</Card>
	{/if}
</main>

<style>
	.perfil-page {
		display: flex;
		flex-direction: column;
		gap: 1.5rem;
	}

	.perfil-header {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
	}

	/* Mesma escala de título de página das demais rotas do shell. */
	.perfil-title {
		margin: 0;
		color: var(--text-strong);
		font: 800 1.625rem/1.2 var(--app-font-display);
		letter-spacing: -0.025em;
	}

	.conexao-item {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		min-width: 0;
	}

	.conexao-nome {
		flex: 1 1 auto;
		min-width: 0;
		overflow: hidden;
		color: var(--text-body);
		font-size: 0.8rem;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.conexao-selo {
		flex: 0 0 auto;
		border: 1px solid var(--border-subtle);
		border-radius: 999px;
		padding: 0.1rem 0.45rem;
		color: var(--text-subtle);
		font-size: 0.62rem;
		white-space: nowrap;
	}

	.conexao-count {
		color: var(--text-subtle);
		font-weight: 500;
	}

	.perfil-page :global(.perfil-card) {
		border-radius: var(--app-radius-lg);
		padding: 1.25rem;
	}

	.conexao-feedback {
		margin: 0;
		border-radius: var(--app-radius-md);
		padding: 0.5rem 0.7rem;
		font-size: 0.74rem;
		font-weight: 600;
	}

	.conexao-feedback.error {
		border: 1px solid var(--alert-danger-border);
		background: var(--alert-danger-bg);
		color: var(--alert-danger-fg);
	}

	.conexao-feedback.success {
		border: 1px solid var(--alert-success-border);
		background: var(--alert-success-bg);
		color: var(--alert-success-fg);
	}
</style>
