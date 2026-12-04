<script lang="ts">
	import type { BadgeTier } from '#lib/badges.ts';

	let {
		tier = 'common',
		reliefSvg = null,
		size = 'medium',
		locked = false
	}: {
		tier?: BadgeTier;
		reliefSvg?: string | null;
		size?: 'small' | 'medium' | 'large';
		locked?: boolean;
	} = $props();
</script>

<div class="medal-stage {size}" class:locked aria-hidden="true">
	<div class="medal {tier}">
		<div class="rim"></div>
		<div class="face">
			<div class="relief">
				{#if reliefSvg}
					<span class="relief-mask" style:mask-image={`url("data:image/svg+xml,${encodeURIComponent(reliefSvg)}")`}></span>
				{:else}
					<svg viewBox="0 0 100 100"><path d="M50 8 61 36l30 2-23 19 8 29-26-16-26 16 8-29L9 38l30-2Z" /></svg>
				{/if}
			</div>
		</div>
		<div class="edge"></div>
	</div>
	{#if tier !== 'common'}<div class="aura"></div>{/if}
</div>

<style>
	.medal-stage { --size: 9rem; position: relative; display: grid; width: var(--size); height: var(--size); place-items: center; perspective: 800px; }
	.medal-stage.small { --size: 5.5rem; }
	.medal-stage.large { --size: 14rem; }
	.medal { position: relative; z-index: 1; width: 82%; height: 82%; transform: rotateX(8deg) rotateY(-12deg); transform-style: preserve-3d; transition: transform .45s cubic-bezier(.2,.8,.2,1); }
	.medal-stage:hover .medal { transform: rotateX(-5deg) rotateY(15deg) translateY(-4px); }
	.face, .rim, .edge { position: absolute; inset: 0; border-radius: 50%; }
	.edge { transform: translateZ(-9px); background: #625d68; box-shadow: 0 10px 22px #0009; }
	.rim { transform: translateZ(1px); background: linear-gradient(135deg,#fafafa,#7e8490 35%,#f6f6f7 55%,#565b64); box-shadow: inset 0 0 0 2px #fff6, inset 0 0 0 7px #31343a; }
	.face { inset: 10%; display: grid; place-items: center; transform: translateZ(7px); overflow: hidden; background: radial-gradient(circle at 36% 28%,#f7f7f7,#9399a3 62%,#555b65); box-shadow: inset 6px 8px 12px #fff8, inset -8px -10px 14px #1118; }
	.relief { width: 58%; height: 58%; filter: drop-shadow(2px 3px 1px #0007) drop-shadow(-1px -1px 1px #fff8); color: #868b94; }
	.relief :global(svg) { width: 100%; height: 100%; fill: currentColor; stroke: currentColor; }
	.relief-mask { display: block; width: 100%; height: 100%; background: currentColor; mask: center / contain no-repeat; }
	.rare .rim { background: linear-gradient(135deg,#d8ffff,#397bdd 33%,#8ffaff 58%,#263eaa); }
	.rare .face { background: radial-gradient(circle at 35% 25%,#e4ffff,#3c8ddc 58%,#162e82); }
	.rare .relief { color: #aeeeff; }
	.legendary .rim { background: linear-gradient(135deg,#fff8b8,#f0a20b 32%,#fff08a 54%,#c25a00); }
	.legendary .face { background: radial-gradient(circle at 35% 25%,#fff5a7,#e89b12 55%,#79350a); }
	.legendary .relief { color: #ffe875; }
	.aura { position: absolute; inset: 5%; border-radius: 50%; background: conic-gradient(from 0deg,transparent,#74dfff88,transparent,#8a5cff88,transparent); filter: blur(12px); animation: spin 8s linear infinite; }
	.medal.legendary + .aura { background: conic-gradient(from 0deg,transparent,#ffd75aaa,#ff672faa,transparent,#fff3a0aa); animation-duration: 5s; }
	.locked { filter: grayscale(1); opacity: .52; }
	@keyframes spin { to { transform: rotate(360deg); } }
	@media (prefers-reduced-motion: reduce) { .aura { animation: none; } .medal { transition: none; } }
</style>
