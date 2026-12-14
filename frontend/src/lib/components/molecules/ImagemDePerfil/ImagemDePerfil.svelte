<script lang="ts">
	import {
		imagemDePerfilSrcset,
		imagemDePerfilUrl,
		type ImagemDePerfil,
		type TamanhoImagem
	} from '#lib/perfil.ts';
	import { authorInitial } from '#lib/social.ts';

	let {
		nome,
		email,
		imagem,
		tamanho = 512,
		classe = ''
	}: {
		nome: string;
		email: string;
		imagem: ImagemDePerfil | null;
		tamanho?: TamanhoImagem;
		classe?: string;
	} = $props();

	let indisponivel = $state<string | null>(null);

	const inicial = $derived(authorInitial({ id: '', nome, email }));
</script>

{#if imagem && indisponivel !== imagem.versao}
	<img
		class="imagem-de-perfil object-cover {classe}"
		src={imagemDePerfilUrl(imagem.versao, tamanho)}
		srcset={imagemDePerfilSrcset(imagem.versao, tamanho)}
		sizes="{tamanho}px"
		alt=""
		width={tamanho}
		height={tamanho}
		decoding="async"
		onerror={() => (indisponivel = imagem.versao)}
	/>
{:else}
	<span class="imagem-de-perfil grid place-items-center {classe}" aria-hidden="true">
		{inicial}
	</span>
{/if}
