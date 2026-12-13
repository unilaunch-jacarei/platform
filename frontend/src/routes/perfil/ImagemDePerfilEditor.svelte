<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { onDestroy, tick } from 'svelte';
	import Button from '#lib/components/atoms/Button/Button.svelte';
	import FormAlert from '#lib/components/molecules/FormAlert/FormAlert.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import {
		deslocarEnquadramento,
		ENQUADRAMENTO_PADRAO,
		recorteQuadrado,
		validarImagemDePerfil,
		type Enquadramento,
		type Perfil
	} from '#lib/perfil.ts';

	type ResultadoImagem = { erroImagem?: string; sucessoImagem?: string } | null;

	let { perfil, form }: { perfil: Perfil; form: ResultadoImagem } = $props();

	const LADO_DA_PREVIA = 320;
	const PASSO_DE_MOVIMENTO = 24;

	let campo = $state<HTMLInputElement | null>(null);
	let canvas = $state<HTMLCanvasElement | null>(null);
	let imagem = $state<ImageBitmap | null>(null);
	let recorte = $state<Blob | null>(null);
	let enquadramento = $state<Enquadramento>({ ...ENQUADRAMENTO_PADRAO });
	let nomeDoArquivo = $state('');
	let erro = $state('');
	let enviando = $state(false);
	let removendo = $state(false);
	let confirmandoRemocao = $state(false);
	let arraste = $state<{ x: number; y: number } | null>(null);
	let quadro = 0;

	const erroDoForm = $derived(form?.erroImagem ?? '');
	const sucessoDoForm = $derived(form?.sucessoImagem ?? '');
	const editando = $derived(imagem !== null);

	function limparSelecao() {
		if (quadro) cancelAnimationFrame(quadro);
		quadro = 0;
		imagem?.close();
		imagem = null;
		recorte = null;
		nomeDoArquivo = '';
		enquadramento = { ...ENQUADRAMENTO_PADRAO };
		arraste = null;
	}

	onDestroy(limparSelecao);

	function desenhar() {
		if (!canvas || !imagem) return;
		const contexto = canvas.getContext('2d');
		if (!contexto) return;

		const regiao = recorteQuadrado(imagem.width, imagem.height, enquadramento);
		contexto.clearRect(0, 0, LADO_DA_PREVIA, LADO_DA_PREVIA);
		contexto.imageSmoothingQuality = 'high';
		contexto.drawImage(
			imagem,
			regiao.x,
			regiao.y,
			regiao.lado,
			regiao.lado,
			0,
			0,
			LADO_DA_PREVIA,
			LADO_DA_PREVIA
		);

		canvas.toBlob(
			(blob) => {
				recorte = blob;
				if (!blob) erro = 'Não foi possível gerar o recorte. Tente outra imagem.';
			},
			'image/webp',
			0.9
		);
	}

	function agendarDesenho() {
		if (quadro) return;
		quadro = requestAnimationFrame(() => {
			quadro = 0;
			desenhar();
		});
	}

	function mover(direcaoX: number, direcaoY: number) {
		enquadramento = deslocarEnquadramento(
			enquadramento,
			direcaoX * PASSO_DE_MOVIMENTO,
			direcaoY * PASSO_DE_MOVIMENTO,
			LADO_DA_PREVIA
		);
		agendarDesenho();
	}

	function iniciarArraste(evento: PointerEvent) {
		if (!imagem) return;
		arraste = { x: evento.clientX, y: evento.clientY };
		(evento.currentTarget as HTMLCanvasElement).setPointerCapture(evento.pointerId);
	}

	function moverArraste(evento: PointerEvent) {
		if (!arraste) return;
		const deltaX = evento.clientX - arraste.x;
		const deltaY = evento.clientY - arraste.y;
		arraste = { x: evento.clientX, y: evento.clientY };
		enquadramento = deslocarEnquadramento(
			enquadramento,
			deltaX,
			deltaY,
			canvas?.clientWidth || LADO_DA_PREVIA
		);
		agendarDesenho();
	}

	function terminarArraste(evento: PointerEvent) {
		arraste = null;
		const elemento = evento.currentTarget as HTMLCanvasElement;
		if (elemento.hasPointerCapture(evento.pointerId)) {
			elemento.releasePointerCapture(evento.pointerId);
		}
	}

	function redefinirEnquadramento() {
		enquadramento = { ...ENQUADRAMENTO_PADRAO };
		agendarDesenho();
	}

	async function escolher(evento: Event) {
		const entrada = evento.currentTarget as HTMLInputElement;
		const arquivo = entrada.files?.[0] ?? null;
		limparSelecao();
		erro = validarImagemDePerfil(arquivo) ?? '';
		if (!arquivo || erro) {
			entrada.value = '';
			return;
		}

		try {
			imagem = await createImageBitmap(arquivo);
		} catch {
			erro = 'Não foi possível ler a imagem. Envie outro arquivo.';
			entrada.value = '';
			return;
		}

		nomeDoArquivo = arquivo.name;
		confirmandoRemocao = false;
		await tick();
		desenhar();
	}

	function cancelar() {
		if (campo) campo.value = '';
		limparSelecao();
		erro = '';
	}

	const enviar: SubmitFunction = ({ formData, cancel }) => {
		if (!recorte) {
			erro = 'Aguarde o recorte da imagem ficar pronto.';
			cancel();
			return;
		}

		formData.set('imagem', recorte, 'recorte.webp');
		enviando = true;
		return async ({ result, update }) => {
			try {
				if (result.type === 'success') {
					if (campo) campo.value = '';
					limparSelecao();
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

	<div class="painel" class:previa={editando}>
		<div class="moldura">
			{#if editando}
				<!-- O recorte quadrado usa a área visível como janela da foto original. -->
				<div class="janela" role="img" aria-label="Prévia do recorte da foto">
					<canvas
						bind:this={canvas}
						class="recorte"
						width={LADO_DA_PREVIA}
						height={LADO_DA_PREVIA}
						onpointerdown={iniciarArraste}
						onpointermove={moverArraste}
						onpointerup={terminarArraste}
						onpointercancel={terminarArraste}
						aria-hidden="true"
					></canvas>
				</div>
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
				{#if editando}
					Prévia de <strong>{nomeDoArquivo}</strong>. Arraste a foto e ajuste o zoom.
				{:else if perfil.imagem}
					Foto atual do seu Perfil.
				{:else}
					Você ainda não enviou uma foto.
				{/if}
			</p>

			{#if editando}
				<div class="enquadramento">
					<label for="perfil-imagem-zoom">Zoom</label>
					<input
						id="perfil-imagem-zoom"
						type="range"
						min="1"
						max="4"
						step="0.05"
						bind:value={enquadramento.zoom}
						oninput={agendarDesenho}
					/>
					<div class="mover" role="group" aria-label="Mover o enquadramento da foto">
						<button type="button" onclick={() => mover(-1, 0)} aria-label="Mover para a esquerda">
							←
						</button>
						<button type="button" onclick={() => mover(0, -1)} aria-label="Mover para cima">
							↑
						</button>
						<button type="button" onclick={() => mover(0, 1)} aria-label="Mover para baixo">
							↓
						</button>
						<button type="button" onclick={() => mover(1, 0)} aria-label="Mover para a direita">
							→
						</button>
					</div>
					<button type="button" class="redefinir" onclick={redefinirEnquadramento}>
						Centralizar
					</button>
				</div>
			{/if}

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
					{#if editando}
						<Button type="submit" disabled={enviando || !recorte}>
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

			{#if perfil.imagem && !editando}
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
				JPEG, PNG ou WebP até 2 MB. O recorte é quadrado e você escolhe o enquadramento.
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
		width: 11rem;
		height: 11rem;
		border-style: dashed;
		border-color: var(--primary);
	}

	.janela {
		width: 100%;
		height: 100%;
	}

	.recorte {
		display: block;
		width: 100%;
		height: 100%;
		touch-action: none;
		cursor: grab;
	}

	.recorte:active {
		cursor: grabbing;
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

	.enquadramento {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem 0.75rem;
	}

	.enquadramento label {
		color: var(--muted-foreground);
		font: 600 0.74rem var(--app-font-display);
	}

	.enquadramento input[type='range'] {
		width: 9rem;
		accent-color: var(--primary);
	}

	.mover {
		display: flex;
		gap: 0.25rem;
	}

	.mover button {
		width: 1.9rem;
		height: 1.9rem;
		cursor: pointer;
		border: 1px solid var(--border);
		border-radius: 0.45rem;
		background: var(--surface);
		color: var(--foreground);
		font-size: 0.9rem;
		line-height: 1;
	}

	.redefinir {
		cursor: pointer;
		border: 0;
		padding: 0;
		background: none;
		color: var(--primary-text);
		font: 600 0.74rem var(--app-font-body);
		text-decoration: underline;
		text-underline-offset: 3px;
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
	.mover button:focus-visible,
	.redefinir:focus-visible,
	form input:focus-visible + .botoes .seletor {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.mover button:hover,
	.redefinir:hover {
		color: var(--foreground);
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
