<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { onDestroy } from 'svelte';
	import Button from '#lib/components/atoms/Button/Button.svelte';
	import FormAlert from '#lib/components/molecules/FormAlert/FormAlert.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import { validarImagemDePerfil, type Perfil } from '#lib/perfil.ts';

	type ResultadoImagem = { erroImagem?: string; sucessoImagem?: string } | null;

	let { perfil, form }: { perfil: Perfil; form: ResultadoImagem } = $props();

	let campo = $state<HTMLInputElement | null>(null);
	let previa = $state<string | null>(null);
	let nomeDoArquivo = $state('');
	let erro = $state('');
	let enviando = $state(false);
	let removendo = $state(false);
	let confirmandoRemocao = $state(false);

	const erroDoForm = $derived(form?.erroImagem ?? '');
	const sucessoDoForm = $derived(form?.sucessoImagem ?? '');

	function limparPrevia() {
		if (previa) URL.revokeObjectURL(previa);
		previa = null;
		nomeDoArquivo = '';
	}

	onDestroy(limparPrevia);

	function escolher(evento: Event) {
		const entrada = evento.currentTarget as HTMLInputElement;
		const arquivo = entrada.files?.[0] ?? null;
		limparPrevia();
		erro = validarImagemDePerfil(arquivo) ?? '';
		if (!arquivo || erro) {
			entrada.value = '';
			return;
		}
		previa = URL.createObjectURL(arquivo);
		nomeDoArquivo = arquivo.name;
		confirmandoRemocao = false;
	}

	function cancelar() {
		if (campo) campo.value = '';
		limparPrevia();
		erro = '';
	}

	const enviar: SubmitFunction = () => {
		enviando = true;
		return async ({ result, update }) => {
			try {
				if (result.type === 'success') {
					if (campo) campo.value = '';
					limparPrevia();
					erro = '';
				}
				await update();
			} finally {
				enviando = false;
			}
		};
	};

	const remover: SubmitFunction = () => {
		removendo = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				removendo = false;
				confirmandoRemocao = false;
			}
		};
	};
</script>

<section class="imagem-section" aria-labelledby="imagem-perfil-titulo">
	<header class="section-head">
		<h2 id="imagem-perfil-titulo">Sua foto</h2>
		<p>
			Ela aparece no Perfil e nas áreas da plataforma. Sem foto, usamos a inicial do seu nome.
		</p>
	</header>

	<div class="painel" class:previa={Boolean(previa)}>
		<div class="moldura">
			{#if previa}
				<img class="foto" src={previa} alt="" />
				<span class="selo">Prévia do recorte</span>
			{:else}
				<ImagemDePerfil
					nome={perfil.nome}
					email={perfil.email}
					imagem={perfil.imagem}
					tamanho={512}
					classe="h-full w-full bg-[color-mix(in_srgb,var(--primary)_55%,#170c33)] text-[2.6rem] font-bold text-white"
				/>
			{/if}
		</div>

		<div class="acoes">
			<p class="estado" aria-live="polite">
				{#if previa}
					Prévia de <strong>{nomeDoArquivo}</strong>. Confirme para salvar.
				{:else if perfil.imagem}
					Foto atual do seu Perfil.
				{:else}
					Você ainda não enviou uma foto.
				{/if}
			</p>

			<form method="POST" action="?/imagem" enctype="multipart/form-data" use:enhance={enviar}>
				<input
					bind:this={campo}
					onchange={escolher}
					class="sr-only"
					id="perfil-imagem"
					name="imagem"
					type="file"
					accept="image/jpeg,image/png,image/webp"
				/>
				<div class="botoes">
					{#if previa}
						<Button type="submit" disabled={enviando}>
							{enviando ? 'Enviando…' : 'Salvar foto'}
						</Button>
						<Button type="button" variant="ghost" onclick={cancelar} disabled={enviando}>
							Cancelar
						</Button>
					{:else}
						<label class="seletor" for="perfil-imagem">
							{perfil.imagem ? 'Trocar foto' : 'Enviar foto'}
						</label>
					{/if}
				</div>
			</form>

			{#if perfil.imagem && !previa}
				<form method="POST" action="?/removerImagem" use:enhance={remover}>
					{#if confirmandoRemocao}
						<div class="confirmacao">
							<p>Remover a foto e voltar à inicial?</p>
							<div class="botoes">
								<Button type="submit" variant="destructive" size="sm" disabled={removendo}>
									{removendo ? 'Removendo…' : 'Sim, remover'}
								</Button>
								<Button
									type="button"
									variant="ghost"
									size="sm"
									onclick={() => (confirmandoRemocao = false)}
									disabled={removendo}
								>
									Manter foto
								</Button>
							</div>
						</div>
					{:else}
						<button
							type="button"
							class="remover"
							onclick={() => (confirmandoRemocao = true)}
						>
							Remover foto
						</button>
					{/if}
				</form>
			{/if}

			<p class="ajuda">
				JPEG, PNG ou WebP até 2 MB. O recorte é quadrado, a partir do centro da imagem.
			</p>
		</div>
	</div>

	{#if erro || erroDoForm}
		<p class="erro" role="alert">{erro || erroDoForm}</p>
	{/if}
	{#if sucessoDoForm}
		<FormAlert variant="success" message={sucessoDoForm} class="mt-3" />
	{/if}
</section>

<style>
	.imagem-section {
		margin-top: 2.25rem;
		border-top: 1px solid var(--border);
		padding-top: 1.4rem;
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

	.painel {
		display: flex;
		align-items: center;
		gap: 1.5rem;
		margin-top: 1.25rem;
		border: 1px solid var(--border);
		border-radius: 0.9rem;
		padding: 1.1rem;
		background: var(--surface-soft);
	}

	.moldura {
		position: relative;
		display: grid;
		width: 7.5rem;
		height: 7.5rem;
		flex: 0 0 auto;
		place-items: center;
		overflow: hidden;
		border: 1px solid var(--border-strong);
		border-radius: 0.75rem;
		background: var(--surface);
	}

	.previa .moldura {
		border-style: dashed;
		border-color: var(--primary);
	}

	.foto {
		width: 100%;
		height: 100%;
		object-fit: cover;
	}

	.selo {
		position: absolute;
		bottom: 0;
		left: 0;
		width: 100%;
		padding: 0.2rem 0.35rem;
		background: rgba(8, 9, 26, 0.78);
		color: #f1f5f9;
		font-size: 0.62rem;
		font-weight: 600;
		text-align: center;
	}

	.acoes {
		display: flex;
		min-width: 0;
		flex-direction: column;
		gap: 0.55rem;
	}

	.estado {
		margin: 0;
		color: var(--foreground);
		font-size: 0.84rem;
	}

	.botoes {
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
	}

	.seletor {
		display: inline-flex;
		height: 2.5rem;
		cursor: pointer;
		align-items: center;
		justify-content: center;
		border: 1px solid var(--border);
		border-radius: 0.375rem;
		padding: 0 1rem;
		background: transparent;
		color: var(--foreground);
		font: 600 0.875rem var(--app-font-body);
		transition: background-color 150ms ease-out;
	}

	.seletor:hover {
		background: var(--surface);
	}

	.seletor:focus-visible,
	form input:focus-visible + .botoes .seletor {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.confirmacao {
		display: flex;
		flex-direction: column;
		gap: 0.45rem;
	}

	.confirmacao p {
		margin: 0;
		color: var(--foreground);
		font-size: 0.8rem;
		font-weight: 600;
	}

	.remover {
		cursor: pointer;
		border: 0;
		padding: 0;
		background: none;
		color: var(--destructive);
		font: 600 0.8rem var(--app-font-body);
		text-decoration: underline;
		text-underline-offset: 3px;
	}

	.remover:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.ajuda {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.erro {
		margin: 0.75rem 0 0;
		border: 1px solid color-mix(in srgb, var(--destructive) 35%, transparent);
		border-radius: 0.5rem;
		padding: 0.5rem 0.75rem;
		background: color-mix(in srgb, var(--destructive) 12%, transparent);
		color: var(--destructive);
		font-size: 0.78rem;
		font-weight: 600;
	}

	@media (max-width: 640px) {
		.painel {
			flex-direction: column;
			align-items: flex-start;
		}
	}
</style>
