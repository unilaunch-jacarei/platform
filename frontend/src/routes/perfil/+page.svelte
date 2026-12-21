<script lang="ts">
	import { page } from '$app/state';
	import type { PageData } from './$types';
	import Card from '#lib/components/layouts/Card/Card.svelte';
	import Typography from '#lib/components/atoms/Typography/Typography.svelte';
	import PresencaSelector from '#lib/components/social/PresencaSelector/PresencaSelector.svelte';
	import { papelContaDescricao, papelContaLabel } from '#lib/papel-conta.ts';

	let { data }: { data: PageData } = $props();
	let pathname = $derived(page.url.pathname);
</script>

<svelte:head>
	<title>Currículo Vivo | UniLaunch</title>
	<meta name="description" content="Seu Currículo Vivo na UniLaunch." />
</svelte:head>

<main class="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-8">
	<header class="flex flex-col gap-1">
		<Typography variant="kicker">Currículo Vivo</Typography>
		<Typography variant="h1">{data.usuario?.nome || 'Participante'}</Typography>
	</header>

	{#if data.unavailable}
		<Card class="max-w-none">
			<Typography variant="subtitle">Não foi possível carregar</Typography>
			<Typography variant="caption">
				O serviço está indisponível no momento. Tente novamente em instantes.
			</Typography>
		</Card>
	{:else if !data.usuario}
		<Card class="max-w-none">
			<Typography variant="subtitle">Dados indisponíveis</Typography>
			<Typography variant="caption">Não foi possível carregar seu Currículo Vivo.</Typography>
		</Card>
	{:else}
		<Card class="max-w-none">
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
	{/if}
</main>
