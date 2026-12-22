<script lang="ts">
  import { enhance, type SubmitFunction } from '$app/forms';
  import { tick } from 'svelte';
  import type { PageData } from './$types';
  import Icon from '#lib/components/atoms/Icon/Icon.svelte';
  import Avatar from '#lib/components/social/Avatar/Avatar.svelte';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import ConfirmDialog from '#lib/components/social/ConfirmDialog/ConfirmDialog.svelte';
  import { formatNumber } from '#lib/formatters.ts';
  import {
    categoriaLabel,
    raridadeLabel,
    raridadeTone
  } from '#lib/cosmeticos.ts';
  import {
    LOJA_FILTROS,
    contarPorCategoria,
    cosmeticoClassName,
    filtrarCosmeticosPorCategoria,
    formatPrecoCreditos,
    lojaFiltroHref,
    montarPreviaCosmeticos,
    saldoSuficiente,
    type CosmeticoLojaItem,
    type LojaCategoriaFiltro
  } from '#lib/loja.ts';

  let {
    data,
    form
  }: {
    data: PageData;
    form: { message?: string; error?: string; success?: boolean } | null;
  } = $props();

  let filtro = $derived<LojaCategoriaFiltro>(data.categoria);
  let items = $derived(data.items ?? []);
  let visiveis = $derived(
    filtro === 'todas'
      ? [...items].sort((a, b) => Number(b.categoria === 'capa') - Number(a.categoria === 'capa'))
      : filtrarCosmeticosPorCategoria(items, filtro)
  );
  let contagens = $derived(contarPorCategoria(items));

  // Preview ao vivo no próprio Card de Perfil: parte dos equipados e aplica o
  // Cosmético escolhido na categoria dele, sem alterar o que está salvo.
  const CATEGORIAS_PREVIA = ['moldura', 'capa', 'efeito', 'titulo'] as const;

  let previewId = $state<string | null>(null);
  let previa = $derived(montarPreviaCosmeticos(items, previewId));
  let previewSelecionado = $derived(
    previewId ? (items.find((item) => item.id === previewId) ?? null) : null
  );

  // Compra com confirmação (ConfirmDialog + form oculto, padrão de Oportunidades)
  let confirmarCompraOpen = $state(false);
  let comprando = $state(false);
  let pendingCompra = $state<CosmeticoLojaItem | null>(null);
  let compraForm = $state<HTMLFormElement | null>(null);

  function askComprar(item: CosmeticoLojaItem) {
    pendingCompra = item;
    confirmarCompraOpen = true;
  }

  async function confirmarCompra() {
    if (!pendingCompra || !compraForm) return;
    comprando = true;
    await tick();
    compraForm.requestSubmit();
  }

  const comprarEnhance: SubmitFunction = () => {
    comprando = true;
    return async ({ update }) => {
      await update();
      comprando = false;
      confirmarCompraOpen = false;
      pendingCompra = null;
    };
  };

  // Equipar / desequipar (sem custo extra)
  let equipandoChave = $state<string | null>(null);

  function equiparEnhance(chave: string): SubmitFunction {
    return () => {
      equipandoChave = chave;
      return async ({ update }) => {
        await update();
        equipandoChave = null;
      };
    };
  }

  let categoriasNav = $state<HTMLElement>();
  let previewPanel = $state<HTMLElement>();
  let previewTrigger: HTMLButtonElement | undefined;

  async function limparPreview() {
    previewId = null;
    await tick();
    const focusTarget = previewTrigger?.isConnected
      ? previewTrigger
      : categoriasNav?.querySelector<HTMLElement>('a[aria-current="page"]');
    previewTrigger = undefined;
    focusTarget?.focus();
    focusTarget?.scrollIntoView({ block: 'nearest' });
  }

  async function selecionarPreview(item: CosmeticoLojaItem, trigger: HTMLButtonElement) {
    previewTrigger = trigger;
    previewId = previewId === item.id ? null : item.id;
    await tick();
    if (previewId && previewPanel && window.matchMedia('(max-width: 1030px)').matches) {
      previewPanel.focus();
      previewPanel.scrollIntoView({ block: 'center' });
    }
  }
</script>

<svelte:head>
  <title>Loja | UniLaunch</title>
  <meta
    name="description"
    content="Loja de Cosméticos da UniLaunch: use seus Créditos para personalizar moldura, capa, efeito e título do seu perfil."
  />
</svelte:head>

<section class="loja-page" aria-labelledby="loja-heading">
  <header class="loja-hero">
    <div class="hero-copy">
      <div class="hero-title-row">
        <span class="hero-icon" aria-hidden="true">
          <Icon name="store" size={20} />
        </span>
        <h1 id="loja-heading">Loja</h1>
      </div>
      <p>
        Experimente os itens no seu perfil. Ganhe Créditos ao conquistar Badges.
      </p>
    </div>

    <div class="saldo-card">
      <span class="saldo-label">Seu saldo</span>
      <strong class="saldo-value tabular-nums">
        <Icon name="coins" size={18} />
        <span>{formatNumber(data.saldo)} Créditos</span>
      </strong>
      <a href="/badges" class="saldo-link">
        <span>Conquistar mais Créditos</span>
        <Icon name="arrow-right" size={14} />
      </a>
    </div>
  </header>

  <nav bind:this={categoriasNav} class="tabs-bar" aria-label="Categorias de Cosméticos">
    {#each LOJA_FILTROS as tab (tab.key)}
      <a
        href={lojaFiltroHref(tab.key)}
        class="tab-link"
        class:active={filtro === tab.key}
        aria-current={filtro === tab.key ? 'page' : undefined}
      >
        <span>{tab.label}</span>
        <span class="tab-count tabular-nums">{contagens[tab.key]}</span>
      </a>
    {/each}
  </nav>

  {#if form?.error}
    <div class="feedback error" role="alert">
      <Icon name="info" size={16} />
      <span>{form.error}</span>
    </div>
  {:else if form?.message}
    <div class="feedback success" role="status">
      <Icon name="check" size={16} />
      <span>{form.message}</span>
    </div>
  {/if}

  {#if data.unavailable}
    <div class="empty-state">
      <h2>Não foi possível carregar a Loja</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </div>
  {:else}
    <div class="loja-layout">
      <div class="catalogo-column">
        {#if visiveis.length === 0}
          <div class="empty-state">
            <h2>Nenhum Cosmético nesta categoria</h2>
            <p>Novos itens chegam à Loja com o tempo. Explore as outras categorias.</p>
          </div>
        {:else}
          <div class="shop-grid">
            {#each visiveis as item (item.id)}
              {@const podeComprar = saldoSuficiente(item, data.saldo)}
              {@const emPreview = previewId === item.id}
              <article
                class="shop-card"
                class:equipped={item.equipped}
                class:previewing={emPreview}
                data-raridade={item.raridade}
              >
                <div class="card-art" aria-hidden="true">
                  {#if item.categoria === 'moldura'}
                    <span class="art-avatar-frame {cosmeticoClassName('moldura', item.tokenKey)}">
                      <Avatar name={data.userName} size="lg" />
                    </span>
                  {:else if item.categoria === 'capa'}
                    <span class="art-cover {cosmeticoClassName('capa', item.tokenKey)}"></span>
                  {:else if item.categoria === 'efeito'}
                    <span class="art-effect {cosmeticoClassName('efeito', item.tokenKey)}">
                      <span class="art-effect-text">{data.userName}</span>
                    </span>
                  {:else}
                    <span class={cosmeticoClassName('titulo', item.tokenKey)}>{item.nome}</span>
                  {/if}
                </div>

                <div class="card-top">
                  <h2>{item.nome}</h2>
                  <div class="card-chips">
                    <Chip tone={raridadeTone(item.raridade)}>{raridadeLabel(item.raridade)}</Chip>
                    {#if item.owned}
                      <Chip tone="success">
                        <Icon name="check" size={12} />
                        <span>{item.equipped ? 'Equipado' : 'No inventário'}</span>
                      </Chip>
                    {/if}
                  </div>
                </div>

                <p class="card-desc">{item.descricao}</p>

                <div class="card-meta">
                  <span class="categoria-tag">
                    <Icon name="sparkles" size={13} />
                    <span>{categoriaLabel(item.categoria)}</span>
                  </span>
                  <span class="preco-tag tabular-nums">
                    <Icon name="coins" size={14} />
                    <span>{formatPrecoCreditos(item.precoCreditos)}</span>
                  </span>
                </div>

                <div class="card-actions">
                  <button
                    type="button"
                    class="btn ghost"
                    aria-pressed={emPreview}
                    onclick={(event) => selecionarPreview(item, event.currentTarget)}
                    aria-label={`Experimentar ${item.nome}`}
                  >
                    <Icon name="eye" size={14} />
                    <span>{emPreview ? 'Prévia ativa' : 'Experimentar'}</span>
                  </button>

                  {#if item.owned && item.equipped}
                    <form
                      method="POST"
                      action="?/equipar"
                      use:enhance={equiparEnhance(`${item.id}:off`)}
                    >
                      <input type="hidden" name="categoria" value={item.categoria} />
                      <input type="hidden" name="cosmetico_id" value="" />
                      <button
                        class="btn equipped-btn"
                        type="submit"
                        disabled={equipandoChave !== null}
                      >
                        <Icon name="check" size={14} />
                        <span>
                          {equipandoChave === `${item.id}:off`
                            ? 'Desequipando…'
                            : 'Desequipar'}
                        </span>
                      </button>
                    </form>
                  {:else if item.owned}
                    <form
                      method="POST"
                      action="?/equipar"
                      use:enhance={equiparEnhance(item.id)}
                    >
                      <input type="hidden" name="categoria" value={item.categoria} />
                      <input type="hidden" name="cosmetico_id" value={item.id} />
                      <button
                        class="btn primary"
                        type="submit"
                        disabled={equipandoChave !== null}
                      >
                        <Icon name="check" size={14} />
                        <span>{equipandoChave === item.id ? 'Equipando…' : 'Equipar'}</span>
                      </button>
                    </form>
                  {:else}
                    <button
                      type="button"
                      class="btn primary"
                      disabled={!podeComprar}
                      title={podeComprar ? undefined : 'Créditos insuficientes'}
                      onclick={() => askComprar(item)}
                    >
                      <Icon name="coins" size={14} />
                      <span>{podeComprar ? 'Comprar' : 'Saldo insuficiente'}</span>
                    </button>
                  {/if}
                </div>
              </article>
            {/each}
          </div>
        {/if}
      </div>

      <aside bind:this={previewPanel} tabindex="-1" class="preview-panel" class:trying={!!previewSelecionado} aria-labelledby="preview-heading">
        <div class="preview-header">
          <div>
            <h2 id="preview-heading">Prévia ao vivo</h2>
            <p>Seu perfil na comunidade</p>
          </div>
          {#if previewSelecionado}
            <button
              type="button"
              class="preview-clear"
              onclick={limparPreview}
            >
              Limpar
            </button>
          {/if}
        </div>

        <div class="profile-card {cosmeticoClassName('efeito', previa.efeito?.tokenKey)}">
          <div class="profile-cover {cosmeticoClassName('capa', previa.capa?.tokenKey)}"></div>
          <div class="profile-body">
            <div class="profile-avatar-frame {cosmeticoClassName('moldura', previa.moldura?.tokenKey)}">
              <Avatar name={data.userName} size="xl" />
            </div>
            <div class="profile-names">
              <div class="profile-name-row">
                <strong class="profile-name">{data.userName}</strong>
                {#if previa.titulo}
                  <span class={cosmeticoClassName('titulo', previa.titulo.tokenKey)}>
                    {previa.titulo.nome}
                  </span>
                {/if}
              </div>

            </div>
          </div>

          <dl class="preview-slots">
            {#each CATEGORIAS_PREVIA as categoria}
              <div class="preview-slot">
                <dt>{categoriaLabel(categoria)}</dt>
                <dd class:filled={previa[categoria] !== null}>
                  {previa[categoria]?.nome ?? 'Nenhum'}
                </dd>
              </div>
            {/each}
          </dl>
        </div>

        <p class="preview-note" role="status">
          {#if previewSelecionado}
            Experimentando <strong>{previewSelecionado.nome}</strong>.
            {#if previewSelecionado.equipped}
              Este Cosmético já está em uso no seu perfil.
            {:else if previewSelecionado.owned}
              Use <strong>Equipar</strong> para aplicar ao seu perfil.
            {:else if saldoSuficiente(previewSelecionado, data.saldo)}
              Use <strong>Comprar</strong> para adquirir por {formatPrecoCreditos(previewSelecionado.precoCreditos)}.
              Depois, use <strong>Equipar</strong> para aplicar ao seu perfil.
            {:else}
              Faltam {formatPrecoCreditos(previewSelecionado.precoCreditos - data.saldo)} para comprar este Cosmético.
            {/if}
            A prévia mantém seu equipamento e seu saldo de Créditos.
          {:else}
            Escolha <strong>Experimentar</strong> em um Cosmético para ver como ele fica no seu perfil.
          {/if}
        </p>
      </aside>
    </div>
  {/if}
</section>

<!-- Form oculto acionado pelo ConfirmDialog de compra -->
<form
  bind:this={compraForm}
  method="POST"
  action="?/comprar"
  use:enhance={comprarEnhance}
  class="hidden-form"
  aria-hidden="true"
  tabindex="-1"
>
  <input type="hidden" name="cosmetico_id" value={pendingCompra?.id ?? ''} />
</form>

<ConfirmDialog
  bind:open={confirmarCompraOpen}
  title="Comprar Cosmético?"
  description={pendingCompra
    ? `Você vai usar ${formatPrecoCreditos(pendingCompra.precoCreditos)} do seu saldo para comprar “${pendingCompra.nome}”. Seu saldo após a compra será de ${formatNumber(Math.max(0, data.saldo - pendingCompra.precoCreditos))} Créditos.`
    : ''}
  confirmLabel={comprando ? 'Comprando…' : 'Confirmar compra'}
  cancelLabel="Cancelar"
  busy={comprando}
  onConfirm={confirmarCompra}
  onCancel={() => {
    pendingCompra = null;
  }}
/>

<style>
  .loja-page {
    display: flex;
    flex-direction: column;
    gap: 1.25rem;
    min-width: 0;
  }

  .loja-hero {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 1rem;
    align-items: center;
  }

  .hero-copy {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    max-width: 38rem;
  }

  .hero-title-row {
    display: flex;
    align-items: center;
    gap: 0.65rem;
  }

  .hero-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.25rem;
    height: 2.25rem;
    border-radius: var(--app-radius-md);
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .loja-hero h1 {
    margin: 0;
    color: var(--text-strong);
    font: 700 1.45rem/1.2 var(--app-font-display);
  }

  .loja-hero p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  .saldo-card {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    min-width: 14rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    padding: 0.9rem 1.05rem;
  }

  .saldo-label {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .saldo-value {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    color: var(--text-strong);
    font: 700 1.15rem/1.2 var(--app-font-display);
  }

  .saldo-value :global(svg) {
    color: var(--state-warning);
  }

  .saldo-link {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: var(--brand-strong);
    font: 600 var(--text-size-xs) var(--app-font-body);
    text-decoration: none;
  }

  .saldo-link:hover {
    text-decoration: underline;
  }

  .tabs-bar {
    position: sticky;
    top: 0;
    z-index: 10;
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    border-bottom: 1px solid var(--border-subtle);
    background: var(--surface-page);
    padding: 0.45rem 0;
  }

  .tab-link {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    border-radius: var(--app-radius-md);
    padding: 0.5rem 0.9rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm) var(--app-font-body);
    text-decoration: none;
    transition: background-color 140ms ease, color 140ms ease;
  }

  .tab-link:hover {
    background: var(--surface-soft);
    color: var(--text-strong);
  }

  .tab-link.active {
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .tab-count {
    border-radius: 999px;
    background: var(--surface-card);
    padding: 0.05rem 0.45rem;
    font-size: var(--text-size-xs);
    color: var(--text-muted);
  }

  .feedback {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.7rem 0.95rem;
    font-size: var(--text-size-sm);
  }

  .feedback.error {
    background: var(--state-danger-soft);
    color: var(--state-danger);
    border-color: var(--state-danger);
  }

  .feedback.success {
    background: var(--state-success-soft);
    color: var(--state-success);
    border-color: var(--state-success);
  }

  .loja-layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 20rem;
    align-items: start;
    gap: 1.25rem;
  }

  .catalogo-column {
    min-width: 0;
  }

  .shop-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 17.5rem), 1fr));
    gap: 1rem;
  }

  .shop-card {
    min-width: 0;
    overflow-wrap: anywhere;
    display: flex;
    flex-direction: column;
    gap: 0.7rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1rem;
    transition: border-color 140ms ease, box-shadow 140ms ease, transform 140ms ease;
  }

  .shop-card:hover {
    border-color: var(--border-strong);
    box-shadow: var(--shadow-card-hover);
  }

  .shop-card.previewing {
    border-color: var(--brand);
    box-shadow: var(--shadow-card-hover);
  }

  .shop-card.equipped {
    border-color: var(--state-success);
  }

  .shop-card[data-raridade='rara'] .card-art {
    border-color: var(--rarity-rara);
  }

  .shop-card[data-raridade='epica'] .card-art {
    border-color: var(--rarity-epica);
  }

  .shop-card[data-raridade='lendaria'] .card-art {
    border-color: var(--rarity-lendaria);
  }

  .card-art {
    display: grid;
    place-items: center;
    min-height: 7.5rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    padding: 0.75rem;
    overflow: hidden;
  }

  .card-art:has(.art-cover) {
    padding: 0;
  }

  .card-art:has(.art-avatar-frame) {
    background: radial-gradient(ellipse, var(--rail-active), transparent 75%), var(--surface-page);
  }

  .art-avatar-frame {
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .art-cover {
    display: block;
    width: 100%;
    height: 100%;
    border-radius: var(--app-radius-sm);
  }

  .art-effect {
    display: grid;
    place-items: center;
    width: 100%;
    min-height: 4.5rem;
    border-radius: var(--app-radius-sm);
    padding: 0.5rem;
  }

  .art-effect-text {
    font: 700 var(--text-size-sm) var(--app-font-display);
    color: var(--text-strong);
  }

  .card-top {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .card-top h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-body) / 1.25 var(--app-font-display);
  }

  .card-chips {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 0.3rem;
  }

  .card-desc {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
    flex: 1;
  }

  .card-meta {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .categoria-tag,
  .preco-tag {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
  }

  .preco-tag {
    color: var(--text-strong);
    font-weight: 600;
  }

  .preco-tag :global(svg) {
    color: var(--state-warning);
  }

  .card-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    padding-top: 0.15rem;
  }

  .card-actions form {
    display: contents;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-height: 2.25rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.55rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    cursor: pointer;
    transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;
  }

  .btn:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  .btn:disabled {
    cursor: not-allowed;
  }

  .btn.ghost {
    background: transparent;
    border-color: var(--border-subtle);
    color: var(--text-body);
  }

  .btn.ghost:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .btn.ghost[aria-pressed='true'] {
    border-color: var(--brand);
    color: var(--brand-strong);
    background: var(--brand-soft);
  }

  .btn.primary {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.primary:disabled {
    color: var(--text-muted);
    background: var(--surface-soft);
  }

  .btn.primary:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .btn.equipped-btn {
    background: var(--state-success-soft);
    border-color: var(--state-success);
    color: var(--state-success);
  }

  .btn.equipped-btn:hover:not(:disabled) {
    background: var(--surface-hover);
  }

  .preview-panel {
    position: sticky;
    top: 5rem;
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1rem;
  }

  .preview-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .preview-header h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-body) / 1.25 var(--app-font-display);
  }

  .preview-header p {
    margin: 0.2rem 0 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.4;
  }

  .preview-clear {
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-muted);
    padding: 0.3rem 0.55rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    cursor: pointer;
  }

  .preview-clear:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .profile-card {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    border-radius: var(--app-radius-md);
    overflow: hidden;
  }

  .profile-card:not([class*="cosmetic-effect-"]) {
    background: var(--surface-soft);
  }

  .profile-cover {
    min-height: 6rem;
  }

  .profile-cover:not([class*="cosmetic-cover-"]) {
    background: var(--profile-cover-bg);
  }

  .profile-body {
    display: flex;
    align-items: flex-end;
    gap: 0.75rem;
    padding: 0 0.85rem;
    margin-top: -1.75rem;
  }

  .profile-avatar-frame {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border-radius: 9999px;
    flex-shrink: 0;
  }

  .profile-names {
    display: flex;
    flex-direction: column;
    gap: 0.15rem;
    padding-bottom: 0.2rem;
    min-width: 0;
  }

  .profile-name-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .profile-name {
    overflow-wrap: anywhere;
    color: var(--text-strong);
    font: 700 var(--text-size-sm) var(--app-font-display);
  }

  .preview-slots {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.5rem;
    margin: 0;
    padding: 0 0.85rem 0.85rem;
  }

  .preview-slot {
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    background: var(--surface-card);
    padding: 0.45rem 0.55rem;
  }

  .preview-slot dt {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .preview-slot dd {
    margin: 0.1rem 0 0;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
  }

  .preview-slot dd.filled {
    color: var(--text-strong);
  }

  .preview-note {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.5;
  }

  .preview-note strong {
    color: var(--text-strong);
  }

  .empty-state {
    grid-column: 1 / -1;
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 2rem 1.25rem;
    text-align: center;
  }

  .empty-state h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg) var(--app-font-display);
  }

  .empty-state p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  .hidden-form {
    display: none;
  }

  @media (max-width: 1030px) {
    .tabs-bar {
      position: static;
    }

    .tab-link {
      padding: 0.5rem;
    }

    .loja-layout {
      grid-template-columns: minmax(0, 1fr);
    }

    .preview-panel:not(.trying) {
      display: none;
    }

    .preview-panel {
      position: static;
      order: -1;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .shop-card,
    .btn,
    .tab-link {
      transition: none;
    }
  }
</style>
