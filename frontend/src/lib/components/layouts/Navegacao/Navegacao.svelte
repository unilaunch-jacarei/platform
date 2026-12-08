<script lang="ts">
	import { page } from '$app/state';
	import { afterNavigate } from '$app/navigation';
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
	const nomes: Record<string, string> = { '/perfil': 'Meu perfil', '/configuracoes': 'Configurações' };
	let titulo = $derived(page.url.pathname.startsWith('/projetos/') ? 'Kanban' :
		destinos.find(({ href }) => href === page.url.pathname)?.nome ?? nomes[page.url.pathname]);
	let menu: HTMLElement;
	let conta: HTMLElement;
	afterNavigate(() => {
		menu?.hidePopover();
		conta?.hidePopover();
	});
</script>

<header class="barra">
	<button type="button" popovertarget="menu-principal" aria-label="Abrir navegação principal">
		<span aria-hidden="true">☰</span> UniLaunch
	</button>
	<strong>{titulo ?? ''}</strong>
	<button class="avatar" type="button" popovertarget="menu-conta" aria-label="Menu da conta">
		{authorInitial(usuario)}
	</button>
</header>
<nav bind:this={menu} id="menu-principal" popover="auto" aria-label="Navegação principal">
	<div class="cabecalho-menu">
		<h2>UniLaunch</h2>
		<button type="button" popovertarget="menu-principal" popovertargetaction="hide" aria-label="Fechar navegação">✕</button>
	</div>
	{#each destinos as destino, indice (destino.href)}
		<a href={destino.href} aria-current={page.url.pathname === destino.href ? 'page' : undefined}>
			<small>0{indice + 1}</small> {destino.nome}
		</a>
	{/each}
</nav>
<section bind:this={conta} id="menu-conta" popover="auto" aria-label="Conta">
	<h2>{authorDisplayName(usuario)}</h2>
	<a href="/perfil">Meu perfil</a>
	<a href="/configuracoes">Configurações</a>
	<form method="POST" action="/logout"><button type="submit">Sair da conta</button></form>
</section>

<style>
	.barra { position:sticky; top:0; z-index:10; display:flex; align-items:center; gap:2rem; padding:.6rem clamp(1rem,3vw,2rem); border-bottom:1px solid var(--border); background:var(--topbar-bg); color:var(--foreground); }
	button { cursor:pointer; font:inherit; }
	.barra button { min-height:44px; font-family:var(--app-font-display); font-weight:800; }
	.barra strong { font-size:.9rem; }
	.avatar { margin-left:auto; width:44px; border-radius:50%; background:linear-gradient(135deg,var(--primary),var(--accent)); color:var(--primary-foreground); }
	[popover] { position:fixed; inset:4rem auto auto 1rem; margin:0; max-height:calc(100dvh - 5rem); overflow:auto; width:min(22rem,calc(100vw - 2rem)); padding:1.25rem; border-radius:1rem; border:1px solid var(--sm-panel-border); background:var(--sm-panel-bg); color:var(--sm-item-color); box-shadow:var(--app-shadow-card); }
	#menu-conta { inset-inline:auto 1rem; width:min(18rem,calc(100vw - 2rem)); }
	#menu-principal { inset:0 auto 0 0; height:100dvh; max-height:none; padding:1.5rem; border-radius:0; }
	#menu-principal a { font:700 1.35rem var(--app-font-display); }
	#menu-principal::backdrop { background:rgb(8 9 26 / 35%); }
	.cabecalho-menu { display:flex; align-items:center; justify-content:space-between; margin-bottom:1.5rem; }
	.cabecalho-menu h2 { margin:0; }
	.cabecalho-menu button { width:44px; height:44px; }
	@media (prefers-reduced-motion:no-preference) {
		#menu-principal:popover-open { animation:abrir .22s ease-out; }
		@keyframes abrir { from { transform:translateX(-100%); } }
	}
	h2 { margin:0 0 .75rem; overflow-wrap:anywhere; font-size:1rem; }
	a, form button { display:block; width:100%; padding:.8rem; border-radius:.6rem; text-align:left; color:inherit; text-decoration:none; }
	a:hover, form button:hover, a[aria-current] { background:var(--accent-soft); }
	small { margin-right:.5rem; color:var(--muted-foreground); }
	@media (max-width:36rem) { .barra { gap:.75rem; } }
</style>
