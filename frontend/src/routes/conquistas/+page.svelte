<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import BadgeMedal from '#lib/components/organisms/BadgeMedal/BadgeMedal.svelte';
	import { formatHours } from '#lib/hours.ts';
	import { badgeProgress, formatBadgeDate, type BadgeAchievement, type BadgeTier } from '#lib/badges.ts';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData } = $props();
	let selected = $state<BadgeAchievement | null>(null);
	let editorOpen = $state(false);
	let previewName = $state('');
	let previewDescription = $state('');
	let previewTier = $state<BadgeTier>('common');
	let previewSvg = $state<string | null>(null);
	let svgError = $state('');
	let readingSvg = $state(false);
	let saving = $state(false);
	let refreshing = $state(false);
	let automatic = $state(true);

	let overview = $derived(data.overview);
	let earned = $derived(overview?.achievements.filter((item) => item.award_id) ?? []);
	let available = $derived(overview?.achievements.filter((item) => !item.award_id) ?? []);
	let canCreate = $derived(Boolean(overview?.can_create_global || overview?.projects.some((p) => p.can_create)));

	const tierNames: Record<BadgeTier, string> = { common: 'Comum', rare: 'Rara', legendary: 'Lendária' };

	function showModal(dialog: HTMLDialogElement) {
		dialog.showModal();
	}

	const create: SubmitFunction = ({ formElement }) => {
		saving = true;
		return async ({ result, update }) => {
			try {
				if (result.type === 'success') {
					formElement.closest('dialog')?.close();
					previewName = '';
					previewDescription = '';
					previewTier = 'common';
					previewSvg = null;
					svgError = '';
					automatic = true;
				}
				await update();
			} finally {
				saving = false;
			}
		};
	};

	const evaluate: SubmitFunction = () => {
		refreshing = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				refreshing = false;
			}
		};
	};

	async function readSvg(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		const file = input.files?.[0];
		svgError = '';
		previewSvg = null;
		if (!file) return;
		if (file.type !== 'image/svg+xml' && !file.name.toLowerCase().endsWith('.svg')) {
			svgError = 'Escolha um arquivo SVG.'; return;
		}
		if (file.size > 32 * 1024) { svgError = 'O SVG deve ter até 32 KiB.'; return; }
		readingSvg = true;
		try {
			const content = await file.text();
			if (input.isConnected && input.closest('dialog')?.open) previewSvg = content;
		} catch {
			svgError = 'Não foi possível ler o SVG. Selecione o arquivo novamente.';
		} finally {
			readingSvg = false;
		}
	}
</script>

<svelte:head><title>Conquistas | UniLaunch</title><meta name="description" content="Badges, certificados e progresso das conquistas." /></svelte:head>

<main class="achievements-page">
	<header class="hero">
		<div><p class="eyebrow">Sua jornada</p><h1>Conquistas</h1><p>Acompanhe sua evolução e celebre cada marco alcançado.</p></div>
		<div class="hero-actions">
			<form method="POST" action="?/evaluate" use:enhance={evaluate}>
				<button class="secondary" type="submit" disabled={refreshing}>
					{refreshing ? 'Atualizando…' : '↻ Atualizar progresso'}
				</button>
			</form>
			{#if canCreate}<button class="primary" type="button" onclick={() => editorOpen = true}>＋ Nova conquista</button>{/if}
		</div>
	</header>

	{#if form?.badgeError && !editorOpen}<p class="alert" role="alert">{form.badgeError}</p>{/if}
	{#if form?.badgeSuccess}<p class="notice" role="status">{form.badgeSuccess}</p>{/if}

	{#if data.unavailable || !overview}
		<section class="empty"><h2>Não foi possível carregar as conquistas</h2><p>Tente novamente em instantes.</p></section>
	{:else}
		<div class="resumo-colecao">
			<label for="progresso-colecao">Progresso geral das conquistas</label>
			<strong>{earned.length} / {overview.achievements.length}</strong>
			<progress id="progresso-colecao" max={overview.achievements.length || 1} value={earned.length}></progress>
		</div>
		<section aria-labelledby="earned-title">
			<div class="section-heading"><div><p class="eyebrow">Coleção</p><h2 id="earned-title">Badges conquistadas</h2></div><span>{earned.length} de {overview.achievements.length}</span></div>
			{#if earned.length}
				<div class="badge-grid earned-grid">
					{#each earned as achievement (achievement.badge.id)}
						<button class="badge-card {achievement.badge.tier}" type="button" onclick={() => selected = achievement}>
							<BadgeMedal tier={achievement.badge.tier} reliefSvg={achievement.badge.relief_svg} />
							<div class="card-copy"><span class="tier">{tierNames[achievement.badge.tier]}</span><h3>{achievement.badge.name}</h3><p>{achievement.badge.description ?? 'Conquista desbloqueada.'}</p><small>Emitida em {formatBadgeDate(achievement.awarded_at)}</small></div>
						</button>
					{/each}
				</div>
			{:else}<div class="empty"><h3>Sua coleção começa aqui</h3><p>Avance nos requisitos abaixo para conquistar sua primeira badge.</p></div>{/if}
		</section>

		<section aria-labelledby="available-title">
			<div class="section-heading"><div><p class="eyebrow">Próximos marcos</p><h2 id="available-title">Conquistas disponíveis</h2></div></div>
			<div class="badge-grid">
				{#each available as achievement (achievement.badge.id)}
					{@const progress = badgeProgress(achievement)}
					<article class="badge-card">
						<BadgeMedal tier={achievement.badge.tier} reliefSvg={achievement.badge.relief_svg} size="small" locked />
						<div class="card-copy"><span class="tier">{tierNames[achievement.badge.tier]} · {achievement.board_title ?? 'Global'}</span><h3>{achievement.badge.name}</h3><p>{achievement.badge.description ?? 'Continue evoluindo para desbloquear.'}</p>
							{#if progress !== null}
								<div class="progress-label">
									<span>{formatHours(achievement.completed_seconds ?? 0)} de {formatHours(achievement.target_seconds ?? 0)}</span>
									<strong>{progress}%</strong>
								</div>
								<progress class="progress" value={progress} max="100" aria-label={`Progresso de ${achievement.badge.name}`}></progress>
							{:else}<small>Concedida por mérito por um gestor do projeto.</small>{/if}
						</div>
					</article>
				{:else}
					<p class="empty available-empty">
						{earned.length ? 'Você já conquistou todas as badges disponíveis.' : 'Ainda não há conquistas disponíveis.'}
					</p>
				{/each}
			</div>
		</section>
	{/if}
</main>

{#if selected}
	<dialog use:showModal class="certificate {selected.badge.tier}" aria-labelledby="certificate-title" onclose={() => selected = null}>
		<button class="close" type="button" aria-label="Fechar certificado" onclick={(event) => event.currentTarget.closest('dialog')?.close()}>×</button>
		<div class="certificate-glow"></div><p class="eyebrow">Certificado digital · UniLaunch</p><BadgeMedal tier={selected.badge.tier} reliefSvg={selected.badge.relief_svg} size="large" />
		<p class="certificate-intro">Certificamos a conquista</p><h2 id="certificate-title">{selected.badge.name}</h2><p>{selected.badge.description}</p><div class="issue"><span>Emitida em</span><strong>{formatBadgeDate(selected.awarded_at)}</strong></div><small>Certificado verificável · ID {selected.award_id}</small>
	</dialog>
{/if}

{#if editorOpen}
	<dialog use:showModal class="editor" aria-labelledby="editor-title" onclose={() => {
		editorOpen = false;
		previewSvg = null;
		svgError = '';
	}}>
		<header><div><p class="eyebrow">Gestão</p><h2 id="editor-title">Criar conquista</h2></div><button class="close" type="button" aria-label="Fechar editor" onclick={(event) => event.currentTarget.closest('dialog')?.close()}>×</button></header>
		{#if form?.badgeError}<p class="alert" role="alert">{form.badgeError}</p>{/if}
		<form method="POST" action="?/create" use:enhance={create} class="editor-grid">
			<div class="fields">
				<label>Nome<input name="name" bind:value={previewName} maxlength="120" required /></label>
				<label>Descrição<textarea name="description" bind:value={previewDescription} rows="3"></textarea></label>
				<div class="field-row"><label>Raridade<select name="tier" bind:value={previewTier}><option value="common">Comum</option><option value="rare">Rara</option><option value="legendary">Lendária</option></select></label>
				<label>Projeto<select name="board_id">{#if overview?.can_create_global}<option value="">Global</option>{/if}{#each overview?.projects.filter((p) => p.can_create) ?? [] as project}<option value={project.id}>{project.title}</option>{/each}</select></label></div>
				<label>Forma em relevo <span>SVG monocromático, até 32 KiB</span><input type="file" accept=".svg,image/svg+xml" onchange={readSvg} disabled={readingSvg} /></label><input type="hidden" name="relief_svg" value={previewSvg ?? ''} />{#if svgError}<p class="field-error" role="alert">{svgError}</p>{/if}
				<fieldset><legend>Como desbloquear?</legend><label class="radio"><input type="radio" name="grant_type" value="automatic" checked={automatic} onchange={() => automatic = true} />Automaticamente por horas</label><label class="radio"><input type="radio" name="grant_type" value="merit" checked={!automatic} onchange={() => automatic = false} />Por mérito do gestor</label></fieldset>
				{#if automatic}<label>Horas necessárias<input name="criteria_value" type="number" min="1" value="10" required /></label>{/if}
				<button class="primary submit" type="submit" disabled={saving || readingSvg || Boolean(svgError)}>
					{saving ? 'Criando…' : 'Criar conquista'}
				</button>
			</div>
			<aside class="preview {previewTier}"><span>Prévia</span><BadgeMedal tier={previewTier} reliefSvg={previewSvg} size="large" /><div><b>{tierNames[previewTier]}</b><h3>{previewName || 'Conquista sem nome'}</h3><p>{previewDescription}</p></div></aside>
		</form>
	</dialog>
{/if}

<style>
	.resumo-colecao {
		display: grid;
		grid-template-columns: 1fr auto;
		gap: .6rem;
		max-width: 64rem;
		margin: 0 auto 1.5rem;
		padding: 1rem;
		border: 1px solid var(--border);
		border-radius: 1rem;
		background: var(--card);
		font-size: .85rem;
	}
	.resumo-colecao progress { grid-column: 1 / -1; width: 100%; height: .5rem; appearance: none; border: 0; border-radius: 1rem; overflow: hidden; background: var(--secondary); }
	.resumo-colecao progress::-webkit-progress-bar { background: var(--secondary); }
	.resumo-colecao progress::-webkit-progress-value { background: var(--primary); }
	.resumo-colecao progress::-moz-progress-bar { background: var(--primary); }
	.achievements-page { min-height: calc(100vh - 4.4rem); padding: 1.5rem 1rem 4rem; color:var(--foreground); background: var(--background); }
	.hero,.section-heading { display:flex; align-items:end; justify-content:space-between; gap:2rem; max-width:64rem; margin:0 auto 2rem; }
	.hero { align-items:center; padding-bottom:2.5rem; border-bottom:1px solid var(--border); }
	h1,h2,h3,p { margin:0; } h1 { font:800 1.5rem var(--app-font-display); letter-spacing:-.06em; } h2 { font:750 1.55rem var(--app-font-display); } h3 { font:750 1.05rem var(--app-font-display); }
	.hero p:not(.eyebrow), .card-copy p { color:var(--muted-foreground); line-height:1.55; }
	.eyebrow,.tier { color:var(--accent); font-size:.68rem; font-weight:800; letter-spacing:.15em; text-transform:uppercase; }
	.hero-actions { display:flex; gap:.7rem; } button { font:inherit; } .primary,.secondary { border-radius:.7rem; padding:.75rem 1rem; cursor:pointer; font-weight:750; } .primary { border:0; background:linear-gradient(135deg,var(--primary),var(--accent)); color:var(--primary-foreground); box-shadow:var(--glow-primary); } .secondary { border:1px solid var(--border); background:var(--secondary); color:var(--secondary-foreground); }
	section { max-width:64rem; margin:0 auto 3.5rem; }.section-heading span { color:var(--muted-foreground); font-size:.8rem; }.section-heading h2 { margin-top:.25rem; }
	.badge-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:1rem; }.badge-card { display:flex; flex-direction:column; overflow-wrap:anywhere; align-items:center; gap:1rem; min-height:10rem; box-sizing:border-box; padding:1.25rem; border:1px solid var(--border); border-radius:1rem; background:var(--card); color:inherit; text-align:left; }.earned-grid .badge-card { cursor:pointer; }.earned-grid .badge-card:hover { border-color:var(--accent); transform:translateY(-2px); }.badge-card.rare { background:color-mix(in srgb, var(--card) 90%, var(--accent)); }.badge-card.legendary { background:color-mix(in srgb, var(--card) 90%, var(--yellow)); }.card-copy { flex:1; min-width:0; }.card-copy h3 { margin:.35rem 0; }.card-copy p { font-size:.82rem; }.card-copy small { display:block; margin-top:.8rem; color:var(--muted-foreground); font-size:.7rem; }.progress-label { display:flex; justify-content:space-between; margin-top:1rem; color:var(--muted-foreground); font-size:.7rem; }.progress-label strong { color:var(--primary); }.progress { display:block; width:100%; appearance:none; border:0; height:.35rem; margin-top:.4rem; overflow:hidden; border-radius:1rem; background:var(--secondary); }.progress::-webkit-progress-bar { background:var(--secondary); } .progress::-webkit-progress-value { background:var(--accent); } .progress::-moz-progress-bar { background:var(--accent); } .available-empty { box-sizing:border-box; width:100%; } button:disabled { cursor:wait; opacity:.7; }.empty,.alert,.notice { max-width:64rem; margin:0 auto 2rem; padding:1.3rem; border:1px solid var(--border); border-radius:.8rem; background:var(--card); }.empty p { margin-top:.4rem;color:var(--muted-foreground);}.alert { color:var(--destructive);border-color:color-mix(in srgb, var(--destructive) 45%, var(--border))}.notice { color:var(--green);border-color:color-mix(in srgb, var(--green) 45%, var(--border))}
	dialog::backdrop { background:#02030bd9; backdrop-filter:blur(8px); }.certificate,.editor { position:fixed; z-index:21; inset:50% auto auto 50%; margin:0; transform:translate(-50%,-50%); box-sizing:border-box; max-height:92vh; overflow:auto; border:1px solid #535b85; border-radius:1.2rem; color:#edf0fa; box-shadow:0 30px 100px #000; }.close { position:absolute; z-index:3; top:1rem; right:1rem; width:2rem; height:2rem; border:1px solid #ffffff22; border-radius:50%; background:#0b0e20aa; color:white; cursor:pointer; font-size:1.2rem; }.certificate { display:flex; width:min(92vw,44rem); min-height:min(38rem, 85dvh); align-items:center; flex-direction:column; justify-content:center; padding:3rem; overflow:auto; background:radial-gradient(circle at 50% 35%,#26335d,#0b0e20 64%); text-align:center; }.certificate.rare { background:radial-gradient(circle at 50% 35%,#123f6a,#0a1024 66%); }.certificate.legendary { background:radial-gradient(circle at 50% 35%,#744514,#170e16 68%); }.certificate-glow { position:absolute; inset:0; pointer-events:none; background:conic-gradient(transparent,#8367ff18,transparent,#65eaff18,transparent); animation:certificate-spin 14s linear infinite; }.certificate>*:not(.certificate-glow) { z-index:1; }.certificate h2 { margin:.4rem 0;font-size:2rem;}.certificate-intro { color:#8f9ab5;}.issue { display:flex; margin:1.5rem 0; flex-direction:column; color:#9da8c0;}.issue strong { margin-top:.25rem;color:white;}.certificate>small { color:#6f7993; }.editor { width:min(94vw,62rem); padding:1.5rem; background:var(--card); color:var(--foreground); border-color:var(--border-strong); }.editor .close { background:var(--secondary); color:var(--foreground); border-color:var(--border); } .editor>header { position:relative; display:flex; justify-content:space-between; margin-bottom:1.3rem; }.editor-grid { display:grid; grid-template-columns:minmax(0,1fr) minmax(20rem,.9fr); gap:1.5rem; }.fields { display:grid; gap:1rem; }.fields label:not(.radio) { display:grid; gap:.4rem; color:var(--foreground); font-size:.64rem; font-weight:700; }.fields label span { color:var(--muted-foreground);font-size:.68rem;font-weight:400;}.fields input,.fields textarea,.fields select { box-sizing:border-box; width:100%; border:1px solid var(--border-strong); border-radius:.55rem; padding:.7rem; background:var(--input-background); color:var(--foreground); font:inherit; }.field-row { display:grid; grid-template-columns:1fr 1fr; gap:.8rem; } fieldset { border:1px solid var(--border);border-radius:.6rem;color:var(--foreground);} .radio { display:block;margin:.5rem 0;font-size:.64rem;}.radio input { width:auto;margin-right:.5rem;}.field-error { color:var(--destructive);font-size:.75rem;}.submit { margin-top:.5rem;}.preview { display:flex; min-height:30rem; align-items:center; flex-direction:column; justify-content:center; padding:1.5rem; border:1px solid #273459; border-radius:.8rem; background:radial-gradient(circle,#1c2849,#0b0f20 70%); text-align:center;}.preview.rare { background:radial-gradient(circle,#103f6b,#0b1022 70%);}.preview.legendary { background:radial-gradient(circle,#613b12,#160d17 70%);}.preview>span { align-self:flex-start;color:#73809c;font-size:.68rem;text-transform:uppercase;}.preview h3 { margin:.4rem;font-size:1.35rem;}.preview p { color:#929db7;font-size:.8rem;}.preview b { color:#b2a4ff;font-size:.68rem;text-transform:uppercase;}@keyframes certificate-spin { to { transform:rotate(360deg); } }
	@media(max-width:760px){.hero { align-items:flex-start;flex-direction:column;}.hero-actions { width:100%;flex-wrap:wrap;}.editor-grid { grid-template-columns:1fr;}.preview { min-height:24rem;}.certificate { min-height:34rem;padding:2rem 1rem;}.field-row { grid-template-columns:1fr; }}
	@media(prefers-reduced-motion:reduce){.certificate-glow{animation:none;}}
	@media(min-width:640px){.badge-grid { grid-template-columns:repeat(3,minmax(0,1fr)); }}
	@media(min-width:1024px){.badge-grid { grid-template-columns:repeat(4,minmax(0,1fr)); }}
</style>
