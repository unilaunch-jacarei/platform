<script lang="ts">
	import { onMount } from 'svelte';

	let { painel = false }: { painel?: boolean } = $props();
	let elemento: HTMLDivElement;

	onMount(() => {
		const preferencia = matchMedia('(prefers-reduced-motion: reduce)');
		let geracao = 0;
		let encerrar: (() => void) | undefined;

		async function atualizar() {
			const atual = ++geracao;
			encerrar?.();
			encerrar = undefined;
			if (preferencia.matches) return;
			try {
				const { iniciarSimulacao } = await import('./simulacao');
				if (geracao === atual) encerrar = iniciarSimulacao(elemento, painel);
			} catch {
				// O fundo estático mantém o formulário legível quando a GPU está indisponível.
			}
		}
		void atualizar();
		preferencia.addEventListener('change', atualizar);
		return () => {
			geracao++;
			preferencia.removeEventListener('change', atualizar);
			encerrar?.();
		};
	});
</script>

<div bind:this={elemento} class="fundo" class:painel aria-hidden="true"></div>

<style>
	.fundo {
		position: absolute;
		inset: 0;
		z-index: -1;
		pointer-events: none;
		overflow: hidden;
		background: radial-gradient(ellipse at 25% 55%, #5227ff24, transparent 55%),
			radial-gradient(ellipse at 75% 60%, #ff9ffc19, transparent 45%);
	}
	.fundo:has(:global(canvas)) { background: transparent; }
	.fundo :global(canvas) { display: block; width: 100%; height: 100%; opacity: .36; }
	.painel :global(canvas) { opacity: .55; }
</style>
