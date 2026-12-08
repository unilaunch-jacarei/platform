<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import BrandIcon from '@unilaunch/ui/BrandIcon.svelte';
	import { authorDisplayName, authorInitial } from '#lib/social.ts';
	import type { User } from '../../../../app';

	let { usuario }: { usuario: User } = $props();
	const destinos = [
		{ href: '/', nome: 'Visão geral' },
		{ href: '/projetos', nome: 'Meus projetos' },
		{ href: '/comunidade', nome: 'Comunidade' },
		{ href: '/conquistas', nome: 'Conquistas' },
		{ href: '/acompanhamento', nome: 'Acompanhamento' }
	];
	const nomes: Record<string, string> = {
		'/perfil': 'Meu perfil',
		'/configuracoes': 'Configurações'
	};
	let caminho = $derived(page.url.pathname);
	let titulo = $derived(
		caminho.startsWith('/projetos/')
			? 'Kanban'
			: destinos.find(({ href }) => href === caminho)?.nome ?? nomes[caminho]
	);
	let menu: HTMLElement;
	let conta: HTMLElement;

	afterNavigate(({ type }) => {
		if (type === 'enter') return;
		menu?.hidePopover();
		conta?.hidePopover();
	});
</script>

{#snippet marca()}
	<BrandIcon size="sm" />
	<span>UniLaunch</span>
{/snippet}

<header class="barra">
	<button class="marca" type="button" popovertarget="menu-principal" aria-label="Abrir navegação principal">
		{@render marca()}
		<span class="icone-menu" aria-hidden="true">+</span>
	</button>
	{#if titulo}<span class="titulo">{titulo}</span>{/if}
	<button class="avatar" type="button" popovertarget="menu-conta" aria-label="Menu da conta">
		{authorInitial(usuario)}
	</button>
</header>

<nav bind:this={menu} id="menu-principal" popover="auto" aria-label="Navegação principal">
	<div class="painel">
		<button class="marca" type="button" popovertarget="menu-principal" popovertargetaction="hide" aria-label="Fechar navegação">
			{@render marca()}
			<span class="icone-menu" aria-hidden="true">×</span>
		</button>
		<ul>
			{#each destinos as destino, indice (destino.href)}
				{@const secaoAtual = caminho === destino.href || caminho.startsWith(destino.href + '/')}
				<li>
					<a href={destino.href} aria-current={secaoAtual ? (caminho === destino.href ? 'page' : 'location') : undefined}>
						<small aria-hidden="true">0{indice + 1}</small>
						{destino.nome}
					</a>
				</li>
			{/each}
		</ul>
	</div>
</nav>

<section bind:this={conta} id="menu-conta" popover="auto" aria-label="Conta">
	<h2>{authorDisplayName(usuario)}</h2>
	<a href="/perfil" aria-current={caminho === '/perfil' ? 'page' : undefined}>Meu perfil</a>
	<a href="/configuracoes" aria-current={caminho === '/configuracoes' ? 'page' : undefined}>Configurações</a>
	<form method="POST" action="/logout"><button type="submit">Sair da conta</button></form>
</section>

<style>
	.barra {
		position: sticky;
		top: 0;
		z-index: 10;
		display: flex;
		align-items: center;
		gap: clamp(.75rem, 3vw, 2rem);
		padding: .625rem clamp(1rem, 3vw, 1.5rem);
		border-bottom: 1px solid var(--border);
		background: var(--topbar-bg);
		backdrop-filter: blur(12px);
	}

	button { cursor: pointer; }

	.marca {
		display: flex;
		align-items: center;
		gap: .625rem;
		min-height: 44px;
		border-radius: .75rem;
		color: var(--sm-logo-color);
		font: 800 1rem var(--app-font-display);
	}

	.icone-menu { color: var(--muted-foreground); font-size: 1.25rem; }
	.marca:hover .icone-menu { color: var(--foreground); }
	.titulo { font: 600 .875rem var(--app-font-display); }

	.avatar {
		margin-left: auto;
		width: 44px;
		height: 44px;
		border-radius: 50%;
		background: linear-gradient(135deg, var(--primary), var(--accent));
		color: var(--primary-foreground);
		font-weight: 800;
	}

	#menu-principal {
		position: fixed;
		inset: 0 auto 0 0;
		margin: 0;
		width: min(100vw, 27rem);
		height: 100dvh;
		max-width: none;
		max-height: none;
		overflow: clip;
		background: transparent;
		color: var(--sm-item-color);
	}

	#menu-principal::before, #menu-principal::after {
		content: '';
		position: absolute;
		inset: 0;
		background: #b497cf;
	}

	#menu-principal::after { background: #5227ff; }
	#menu-principal::backdrop { background: rgb(8 9 26 / 45%); }

	.painel {
		position: relative;
		z-index: 1;
		height: 100%;
		overflow-y: auto;
		padding: .625rem clamp(1rem, 3vw, 1.5rem) 2rem;
		border-right: 1px solid var(--sm-panel-border);
		background: var(--sm-panel-bg);
	}

	ul { display: grid; gap: .5rem; margin-top: clamp(1.5rem, 10vh, 6rem); }

	li a {
		display: flex;
		align-items: baseline;
		gap: .75rem;
		font: 800 clamp(1.25rem, 6vw, 2.25rem) var(--app-font-display);
	}

	small { color: var(--muted-foreground); font: 500 .75rem var(--app-font-mono); }

	#menu-conta {
		position: fixed;
		inset: 4.25rem 1rem auto auto;
		margin: 0;
		width: min(18rem, calc(100vw - 2rem));
		max-height: calc(100dvh - 5rem);
		overflow: auto;
		padding: 1rem;
		border: 1px solid var(--sm-panel-border);
		border-radius: 1rem;
		background: var(--sm-panel-bg);
		color: var(--sm-item-color);
		box-shadow: var(--app-shadow-card);
	}

	h2 { margin: 0 0 .5rem; padding-inline: .8rem; overflow-wrap: anywhere; font-size: 1rem; }

	a, form button {
		display: block;
		width: 100%;
		padding: .75rem .8rem;
		border-radius: .75rem;
		text-align: left;
		color: inherit;
		text-decoration: none;
	}

	a:hover, form button:hover, a[aria-current] { background: var(--accent-soft); }
	form button { color: var(--destructive); }

	@media (prefers-reduced-motion: no-preference) {
		#menu-principal:popover-open::before { animation: deslizar .25s ease-out both; }
		#menu-principal:popover-open::after { animation: deslizar .25s .06s ease-out both; }
		#menu-principal:popover-open .painel { animation: deslizar .32s .12s ease-out both; }
		@keyframes deslizar { from { transform: translateX(-100%); } }
	}

	@media (max-width: 23rem) {
		.titulo { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
		.avatar { flex-shrink: 0; }
	}
</style>
