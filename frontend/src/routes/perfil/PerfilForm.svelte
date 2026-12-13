<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { tick, untrack } from 'svelte';
	import Button from '#lib/components/atoms/Button/Button.svelte';
	import CreatableCombobox from '#lib/components/molecules/CreatableCombobox/CreatableCombobox.svelte';
	import FormAlert from '#lib/components/molecules/FormAlert/FormAlert.svelte';
	import FormField from '#lib/components/molecules/FormField/FormField.svelte';
	import SemesterSelect from '#lib/components/molecules/SemesterSelect/SemesterSelect.svelte';
	import { lerValoresPerfil, validarPerfil, type Perfil, type PerfilErros, type PerfilFormValues } from '#lib/perfil.ts';

	type PerfilFormState = {
		values?: PerfilFormValues;
		erros?: PerfilErros;
		erro?: string;
		sucesso?: string;
	} | null;

	let { perfil, form }: { perfil: Perfil; form: PerfilFormState } = $props();

	// Os valores iniciais vêm do resultado da action ou do Perfil carregado no SSR.
	const iniciais: PerfilFormValues = untrack(
		() =>
			form?.values ?? {
				nome: perfil.nome,
				curso_id: perfil.curso?.id ?? '',
				curso_nome: perfil.curso?.nome ?? '',
				semestre: perfil.semestre ? String(perfil.semestre) : '',
				bio: perfil.bio ?? ''
			}
	);

	let valores = $state<PerfilFormValues>({ ...iniciais });
	let erros = $state<PerfilErros>(untrack(() => form?.erros ?? {}));
	let enviando = $state(false);
	let ultimoForm = untrack(() => form);
	const campos: Record<keyof PerfilErros, string> = {
		nome: 'perfil-nome',
		curso: 'perfil-curso',
		semestre: 'perfil-semestre',
		bio: 'perfil-bio'
	};

	$effect(() => {
		if (form === ultimoForm) return;
		ultimoForm = form;
		if (!form) return;
		if (form.values) valores = { ...form.values };
		erros = form.erros ?? {};
	});

	const enviar: SubmitFunction = async ({ formData, cancel }) => {
		const lidos = lerValoresPerfil(formData);
		const novosErros = validarPerfil(lidos);
		erros = novosErros;
		if (Object.keys(novosErros).length) {
			cancel();
			await tick();
			const primeiro = (Object.keys(novosErros) as (keyof PerfilErros)[])[0];
			document.getElementById(campos[primeiro])?.focus();
			return;
		}

		enviando = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				enviando = false;
			}
		};
	};
</script>

<section class="perfil-section" aria-labelledby="dados-academicos-titulo">
	<header class="section-head">
		<h2 id="dados-academicos-titulo">Como você aparece na plataforma</h2>
		<p>O e-mail é somente leitura. Troca de e-mail e senha pertencem às Configurações.</p>
	</header>

	{#if form?.erro && !Object.keys(erros).length}<FormAlert message={form.erro} class="mb-4" />{/if}
	{#if form?.sucesso}<FormAlert variant="success" message={form.sucesso} class="mb-4" />{/if}
	{#if !form?.erro && Object.keys(erros).length}
		<p class="mb-4 rounded-lg border border-destructive/20 bg-destructive/10 p-3 text-xs font-medium text-destructive" role="alert">
			Confira os campos destacados antes de salvar.
		</p>
	{/if}

	<form method="POST" action="?/salvar" use:enhance={enviar} class="grid gap-4" aria-busy={enviando}>
		<div class="grid gap-4 sm:grid-cols-2">
			<FormField
				class="[&_input]:h-11"
				id="perfil-nome"
				name="nome"
				label="Nome"
				autocomplete="name"
				maxlength={255}
				required
				bind:value={valores.nome}
				error={erros.nome}
			/>
			<div class="flex flex-col gap-1.5">
				<span class="text-[0.92rem] font-semibold text-foreground">E-mail</span>
				<input
					id="perfil-email"
					type="email"
					value={perfil.email}
					readonly
					aria-describedby="perfil-email-ajuda"
					class="h-11 rounded-md border border-border bg-input-background/60 px-3 text-sm text-muted-foreground"
				/>
				<p id="perfil-email-ajuda" class="text-xs text-muted-foreground">Somente leitura no Perfil.</p>
			</div>
			<CreatableCombobox
				id="perfil-curso"
				idName="curso_id"
				name="curso_nome"
				label="Curso"
				endpoint="/api/leads/catalog/courses"
				allowCreate={false}
				bind:value={valores.curso_nome}
				bind:selectedId={valores.curso_id}
				placeholder="Busque pelo curso"
				description="Escolha um curso do catálogo aprovado."
				error={erros.curso}
			/>
			<SemesterSelect
				id="perfil-semestre"
				name="semestre"
				label="Semestre"
				description="Entre 1 e 12."
				error={erros.semestre}
				bind:value={valores.semestre}
			/>
		</div>

		<div class="flex flex-col gap-1.5">
			<label for="perfil-bio" class="text-[0.92rem] font-semibold text-foreground">Bio</label>
			<textarea
				id="perfil-bio"
				name="bio"
				rows="4"
				maxlength="500"
				bind:value={valores.bio}
				aria-invalid={erros.bio ? 'true' : undefined}
				aria-describedby={erros.bio ? 'perfil-bio-erro' : 'perfil-bio-ajuda'}
				class="min-h-28 resize-y rounded-md border border-border bg-input-background px-3 py-3 text-sm text-foreground outline-hidden transition-all duration-150 placeholder:text-muted-foreground focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 aria-invalid:border-destructive"
				placeholder="Conte em poucas linhas o que você estuda e constrói."
			></textarea>
			<div class="flex flex-wrap items-center justify-between gap-2">
				{#if erros.bio}
					<p id="perfil-bio-erro" role="alert" class="text-xs font-medium text-destructive">{erros.bio}</p>
				{:else}
					<p id="perfil-bio-ajuda" class="text-xs text-muted-foreground">Até 500 caracteres.</p>
				{/if}
				<span class="text-xs text-muted-foreground" aria-live="polite">{valores.bio.length}/500</span>
			</div>
		</div>

		<div class="flex justify-end">
			<Button type="submit" disabled={enviando}>{enviando ? 'Salvando…' : 'Salvar alterações'}</Button>
		</div>
	</form>
</section>

<style>
	.perfil-section {
		margin-top: 2.25rem;
		border-top: 1px solid var(--border);
		padding-top: 1.4rem;
	}

	.section-head {
		margin-bottom: 1.25rem;
	}

	.section-head h2 {
		margin: 0;
		color: var(--foreground);
		font: 700 1.15rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.section-head p {
		margin: 0.25rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.84rem;
	}
</style>
