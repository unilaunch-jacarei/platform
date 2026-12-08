<script lang="ts">
	import type { PageProps } from './$types';
	let { data, form }: PageProps = $props();
</script>

<svelte:head><title>Configurações | UniLaunch</title></svelte:head>
<main class="mx-auto max-w-3xl p-6">
	<h1 class="mb-6 text-3xl font-bold">Configurações</h1>
	<form method="POST" class="rounded-2xl border border-border bg-card p-6">
		<fieldset>
			<legend class="mb-2 text-xl font-bold">Aparência</legend>
			<p class="mb-4 text-muted-foreground">Escolha o tema para este navegador.</p>
			<label for="tema">Tema</label>
			<select id="tema" name="tema" class="ml-2 rounded-lg border border-border bg-secondary p-2">
				<option value="escuro" selected={!data.temaClaro}>Escuro</option>
				<option value="claro" selected={data.temaClaro}>Claro</option>
			</select>
		</fieldset>
		{#if form?.erro}<p role="alert">{form.erro}</p>{/if}
		<button class="mt-5 rounded-lg bg-primary px-4 py-2 text-primary-foreground" type="submit">Salvar preferência</button>
	</form>
</main>
