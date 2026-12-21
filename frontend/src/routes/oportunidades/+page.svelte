<script lang="ts">
  import { goto } from "$app/navigation";
  import { enhance, type SubmitFunction } from "$app/forms";
  import { tick } from "svelte";
  import type { PageData } from "./$types";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import ConfirmDialog from "#lib/components/social/ConfirmDialog/ConfirmDialog.svelte";
  import { projectTone } from "#lib/palette.ts";
  import {
    buildOportunidadesSearch,
    candidaturaForVaga,
    extractVagaProjetos,
    filterVitrineVagas,
    formatPagamentoPorHora,
    formatPrazoDias,
    formatQuantidadePessoas,
    type OportunidadesFiltro,
    type Vaga
  } from "#lib/vagas.ts";

  let {
    data,
    form
  }: {
    data: PageData;
    form: { message?: string; error?: string; vagaId?: string | null; success?: boolean } | null;
  } = $props();

  let isDesenvolvedor = $derived(data.papelConta === "desenvolvedor");
  let isGerente = $derived(data.papelConta === "gerente");
  let vagas = $derived(data.vagas ?? []);
  let minhasCandidaturas = $derived(data.minhasCandidaturas ?? []);

  // --- Busca e filtros sincronizados na URL ---
  let searchText = $state("");
  let filtro = $derived<OportunidadesFiltro>(data.filtroAtivo ?? "todas");
  let projetoSelecionado = $derived(data.projetoSelecionado ?? null);
  let projetosDisponiveis = $derived(extractVagaProjetos(vagas));

  $effect(() => {
    searchText = data.searchQuery ?? "";
  });

  let vagasVisiveis = $derived(
    filterVitrineVagas(vagas, minhasCandidaturas, {
      q: searchText,
      projeto: projetoSelecionado,
      filtro
    })
  );

  let hasActiveFilters = $derived(
    Boolean(searchText.trim()) || Boolean(projetoSelecionado) || filtro === "minhas"
  );

  function filterHref(overrides: {
    q?: string;
    projeto?: string | null;
    filtro?: OportunidadesFiltro;
  }) {
    const qs = buildOportunidadesSearch({
      q: overrides.q ?? searchText,
      projeto: overrides.projeto === undefined ? projetoSelecionado : overrides.projeto,
      filtro: overrides.filtro ?? filtro
    });
    return `/oportunidades${qs}`;
  }

  let searchTimer: ReturnType<typeof setTimeout> | null = null;

  function onSearchInput(event: Event) {
    const value = (event.currentTarget as HTMLInputElement).value;
    searchText = value;
    if (searchTimer) clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      goto(filterHref({ q: value }), { replaceState: true, reset: false });
    }, 200);
  }

  function clearSearch() {
    searchText = "";
    if (searchTimer) clearTimeout(searchTimer);
    goto(filterHref({ q: "" }), { replaceState: true, reset: false });
  }

  function stateFor(vaga: Vaga) {
    return candidaturaForVaga(minhasCandidaturas, vaga.id);
  }

  function projetoHref(vaga: Vaga): string {
    return `/projetos/${encodeURIComponent(vaga.boardId)}`;
  }

  // --- Formulário de candidatura sob demanda ---
  let openApplyVagaId = $state<string | null>(null);
  let submittingVagaId = $state<string | null>(null);

  function toggleApply(vagaId: string) {
    openApplyVagaId = openApplyVagaId === vagaId ? null : vagaId;
  }

  function applyEnhance(vagaId: string): SubmitFunction {
    return () => {
      submittingVagaId = vagaId;
      return async ({ result, update }) => {
        await update();
        submittingVagaId = null;
        if (result.type === "success") {
          openApplyVagaId = null;
        }
      };
    };
  }

  // --- Confirmação via ConfirmDialog antes de retirar candidatura ---
  let confirmRetirarOpen = $state(false);
  let retirando = $state(false);
  let pendingRetirar = $state<{ candidaturaId: string; vagaTitulo: string } | null>(null);
  let retirarForm = $state<HTMLFormElement | null>(null);

  function askRetirar(candidaturaId: string, vagaTitulo: string) {
    pendingRetirar = { candidaturaId, vagaTitulo };
    confirmRetirarOpen = true;
  }

  async function confirmRetirar() {
    if (!pendingRetirar || !retirarForm) return;
    retirando = true;
    await tick();
    retirarForm.requestSubmit();
  }

  const retirarEnhance: SubmitFunction = () => {
    retirando = true;
    return async ({ update }) => {
      await update();
      retirando = false;
      confirmRetirarOpen = false;
      pendingRetirar = null;
    };
  };
</script>

<svelte:head>
  <title>Oportunidades | UniLaunch</title>
  <meta name="description" content="Vagas em Contratação nos Projetos da UniLaunch." />
</svelte:head>

<div class="oportunidades-page reading-column">
  <header class="page-header">
    <h1>Oportunidades</h1>
    <p class="subtitle">
      Vagas abertas em Projetos em Contratação. Escolha um desafio, confira as Constraints e
      participe do time.
    </p>
  </header>

  {#if form?.error}
    <p class="feedback error" role="alert">{form.error}</p>
  {:else if form?.message}
    <p class="feedback success" role="status">{form.message}</p>
  {/if}

  {#if data.projetoSelecionado}
    <a class="context-link" href={`/projetos/${encodeURIComponent(data.projetoSelecionado)}`}>
      <Icon name="arrow-left" size={15} />
      <span>Voltar para o Projeto</span>
    </a>
  {/if}

  {#if !data.unavailable && vagas.length > 0}
    <section class="filters-bar" aria-label="Filtrar Vagas">
      <div class="search-wrap">
        <Icon name="search" size={16} class="search-icon" />
        <label class="sr-only" for="oportunidades-search">Buscar Vagas</label>
        <input
          id="oportunidades-search"
          type="search"
          name="q"
          autocomplete="off"
          placeholder="Buscar por título, desafio ou Projeto…"
          value={searchText}
          oninput={onSearchInput}
        />
        {#if searchText}
          <button
            type="button"
            class="clear-search"
            aria-label="Limpar busca"
            onclick={clearSearch}
          >
            <Icon name="x" size={14} />
          </button>
        {/if}
      </div>

      <div class="filter-chips" role="group" aria-label="Filtros rápidos">
        <a
          class="filter-chip"
          class:active={filtro === "todas" && !projetoSelecionado}
          href={filterHref({ projeto: null, filtro: "todas" })}
        >
          Todas
        </a>
        {#if data.candidaturasAvailable}
          <a
            class="filter-chip"
            class:active={filtro === "minhas"}
            href={filterHref({ filtro: filtro === "minhas" ? "todas" : "minhas" })}
          >
            <Icon name="briefcase" size={13} />
            <span>Minhas candidaturas</span>
          </a>
        {/if}
        {#each projetosDisponiveis as projeto (projeto.id)}
          <a
            class="filter-chip"
            class:active={projetoSelecionado === projeto.id}
            href={filterHref({
              projeto: projetoSelecionado === projeto.id ? null : projeto.id
            })}
          >
            {projeto.title}
          </a>
        {/each}
      </div>
    </section>
  {/if}

  {#if data.unavailable}
    <section class="empty-state">
      <h2>Não foi possível carregar as Vagas</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if vagas.length === 0}
    <section class="empty-state">
      <h2>Nenhuma Vaga publicada ainda</h2>
      <p>
        Quando um Gerente lançar um Projeto em Contratação com Vagas, elas aparecem aqui para
        Candidatura.
      </p>
    </section>
  {:else if vagasVisiveis.length === 0}
    <section class="empty-state">
      <h2>Nenhuma Vaga corresponde aos filtros</h2>
      <p>Tente remover o filtro ou buscar por outro termo.</p>
      {#if hasActiveFilters}
        <a class="btn secondary" href="/oportunidades">Limpar filtros</a>
      {/if}
    </section>
  {:else}
    <ul class="vaga-list">
      {#each vagasVisiveis as vaga (vaga.id)}
        {@const estado = stateFor(vaga)}
        {@const tone = projectTone(vaga.board?.title ?? vaga.boardId)}
        <li class="vaga-card">
          <div class="card-head">
            <div class="project-badge" style:--badge-bg={tone.bgVar} style:--badge-fg={tone.fgVar} aria-hidden="true">
              {(vaga.board?.title ?? "P").slice(0, 1).toUpperCase()}
            </div>
            <div class="title-block">
              <h2>{vaga.titulo}</h2>
              {#if vaga.board}
                <a class="projeto-link" href={projetoHref(vaga)}>
                  {vaga.board.title}
                </a>
              {/if}
            </div>
            <div class="card-rate tabular-nums">
              <Chip tone="brand">{formatPagamentoPorHora(vaga.pagamentoPorHora)}</Chip>
            </div>
          </div>

          <div class="card-chips">
            <Chip tone="neutral">
              <Icon name="users" size={13} />
              <span>{formatQuantidadePessoas(vaga.quantidadePessoas)}</span>
            </Chip>
            {#if formatPrazoDias(vaga.prazoDias)}
              <Chip tone="info">
                <Icon name="calendar" size={13} />
                <span>Prazo: {formatPrazoDias(vaga.prazoDias)}</span>
              </Chip>
            {/if}
            {#if vaga.constraint}
              <Chip tone="warning">
                <Icon name="clock" size={13} />
                <span>{vaga.constraint.rotulo}</span>
              </Chip>
            {/if}
          </div>

          {#if vaga.descricao}
            <p class="descricao">{vaga.descricao}</p>
          {/if}

          {#if vaga.desafio}
            <section class="desafio">
              <h3>Desafio</h3>
              <p>{vaga.desafio}</p>
            </section>
          {/if}

          <footer class="card-footer">
            {#if estado.state === "candidatado"}
              <div class="footer-status">
                <Chip tone="warning">Candidatura enviada</Chip>
                <span class="state-note">Aguardando análise do Gerente.</span>
              </div>
              <div class="footer-actions">
                <button
                  type="button"
                  class="btn secondary"
                  onclick={() => askRetirar(estado.candidatura.id, vaga.titulo)}
                >
                  Retirar candidatura
                </button>
                {#if vaga.board}
                  <a class="card-link" href={projetoHref(vaga)}>
                    <span>Ver Projeto</span>
                    <Icon name="arrow-right" size={14} />
                  </a>
                {/if}
              </div>
            {:else if estado.state === "selecionada"}
              <div class="footer-status">
                <Chip tone="success">Selecionado</Chip>
                <span class="state-note">Você já é Membro deste Projeto.</span>
              </div>
              <a class="btn default" href={projetoHref(vaga)}>Abrir Projeto</a>
            {:else if estado.state === "rejeitada"}
              <div class="footer-status">
                <Chip tone="danger">Não selecionado</Chip>
                <span class="state-note">Sua Candidatura não foi selecionada desta vez.</span>
              </div>
            {:else if isDesenvolvedor}
              <div class="footer-actions">
                <button
                  type="button"
                  class="btn default"
                  aria-expanded={openApplyVagaId === vaga.id}
                  onclick={() => toggleApply(vaga.id)}
                >
                  {openApplyVagaId === vaga.id ? "Fechar formulário" : "Candidatar-se"}
                </button>
                {#if vaga.board}
                  <a class="card-link" href={projetoHref(vaga)}>
                    <span>Ver Projeto</span>
                    <Icon name="arrow-right" size={14} />
                  </a>
                {/if}
              </div>

              {#if openApplyVagaId === vaga.id}
                <form
                  method="POST"
                  action="?/candidatar"
                  autocomplete="off"
                  use:enhance={applyEnhance(vaga.id)}
                  class="candidatura-form"
                >
                  <input type="hidden" name="vaga_id" value={vaga.id} />
                  <label class="field">
                    <span>Mensagem para o Gerente (opcional)</span>
                    <textarea
                      name="mensagem"
                      rows="3"
                      maxlength="2000"
                      autocomplete="off"
                      placeholder="Conte por que você quer participar…"
                    ></textarea>
                  </label>
                  <div class="apply-actions">
                    <button
                      type="button"
                      class="btn secondary"
                      disabled={submittingVagaId === vaga.id}
                      onclick={() => (openApplyVagaId = null)}
                    >
                      Cancelar
                    </button>
                    <button
                      type="submit"
                      class="btn default"
                      disabled={submittingVagaId === vaga.id}
                      aria-busy={submittingVagaId === vaga.id}
                    >
                      <Icon name="send" size={14} />
                      <span>
                        {submittingVagaId === vaga.id ? "Enviando…" : "Enviar candidatura"}
                      </span>
                    </button>
                  </div>
                </form>
              {/if}
            {:else if isGerente}
              <div class="footer-actions">
                <a class="btn default" href={`${projetoHref(vaga)}/metricas`}>
                  Ver candidatos em Métricas
                </a>
                {#if vaga.board}
                  <a class="card-link" href={projetoHref(vaga)}>
                    <span>Ver Projeto</span>
                    <Icon name="arrow-right" size={14} />
                  </a>
                {/if}
              </div>
            {:else}
              <span class="state-note">Apenas Desenvolvedores podem se candidatar a Vagas.</span>
              {#if vaga.board}
                <a class="card-link" href={projetoHref(vaga)}>
                  <span>Ver Projeto</span>
                  <Icon name="arrow-right" size={14} />
                </a>
              {/if}
            {/if}
          </footer>
        </li>
      {/each}
    </ul>
  {/if}
</div>

<form
  bind:this={retirarForm}
  method="POST"
  action="?/retirar"
  use:enhance={retirarEnhance}
  class="hidden-form"
  aria-hidden="true"
  tabindex="-1"
>
  <input type="hidden" name="candidatura_id" value={pendingRetirar?.candidaturaId ?? ""} />
</form>

<ConfirmDialog
  bind:open={confirmRetirarOpen}
  title="Retirar candidatura?"
  description={pendingRetirar
    ? `Sua Candidatura para “${pendingRetirar.vagaTitulo}” será cancelada.`
    : ""}
  confirmLabel={retirando ? "Retirando…" : "Retirar candidatura"}
  cancelLabel="Manter"
  variant="destructive"
  busy={retirando}
  onConfirm={confirmRetirar}
  onCancel={() => {
    pendingRetirar = null;
  }}
/>

<style>
  .oportunidades-page {
    display: grid;
    align-content: start;
    gap: 1.15rem;
  }

  .hidden-form {
    display: none;
  }

  .page-header {
    display: grid;
    gap: 0.35rem;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 var(--text-size-2xl)/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
  }

  .subtitle {
    margin: 0;
    max-width: 40rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  .context-link {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    justify-self: start;
    color: var(--brand-strong);
    font: 600 var(--text-size-sm) var(--app-font-display);
    text-decoration: none;
  }

  .context-link:hover {
    text-decoration: underline;
  }

  .filters-bar {
    display: grid;
    gap: 0.7rem;
  }

  .search-wrap {
    position: relative;
    display: flex;
    align-items: center;
  }

  .search-wrap :global(.search-icon) {
    position: absolute;
    left: 0.85rem;
    color: var(--text-subtle);
    pointer-events: none;
  }

  .search-wrap input {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.6rem 2.25rem 0.6rem 2.45rem;
    background: var(--surface-input);
    color: var(--text-strong);
    font: 500 var(--text-size-sm) var(--app-font-body);
  }

  .search-wrap input::placeholder {
    color: var(--text-subtle);
  }

  .search-wrap input:focus-visible {
    outline: none;
    border-color: var(--border-focus);
    box-shadow: var(--focus-ring);
  }

  .clear-search {
    position: absolute;
    right: 0.5rem;
    display: grid;
    place-items: center;
    width: 1.75rem;
    height: 1.75rem;
    border: 0;
    border-radius: var(--app-radius-xs);
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
  }

  .clear-search:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .filter-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .filter-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    min-height: 2rem;
    border: 1px solid var(--border-default);
    border-radius: 999px;
    padding: 0.25rem 0.8rem;
    background: var(--surface-card);
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-display);
    text-decoration: none;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease;
  }

  .filter-chip:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .filter-chip.active {
    background: var(--brand-soft);
    border-color: color-mix(in srgb, var(--brand) 38%, transparent);
    color: var(--brand-strong);
  }

  .filter-chip:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .feedback {
    margin: 0;
    border-radius: var(--app-radius-md);
    padding: 0.65rem 0.85rem;
    font-size: var(--text-size-sm);
    font-weight: 500;
  }

  .feedback.error {
    border: 1px solid var(--alert-danger-border);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
  }

  .feedback.success {
    border: 1px solid var(--alert-success-border);
    background: var(--alert-success-bg);
    color: var(--alert-success-fg);
  }

  .vaga-list {
    display: grid;
    gap: 0.9rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .vaga-card {
    display: grid;
    gap: 0.75rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1.1rem 1.2rem;
    background: var(--surface-card);
    transition: border-color 140ms ease;
  }

  .vaga-card:hover {
    border-color: var(--border-strong);
  }

  .card-head {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: start;
    gap: 0.75rem;
  }

  .project-badge {
    display: grid;
    place-items: center;
    width: 2.35rem;
    height: 2.35rem;
    border-radius: var(--app-radius-md);
    background: var(--badge-bg, var(--brand-soft));
    color: var(--badge-fg, var(--brand-strong));
    font: 800 var(--text-size-sm) var(--app-font-display);
    flex: 0 0 auto;
  }

  .title-block {
    display: grid;
    gap: 0.15rem;
    min-width: 0;
  }

  .title-block h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg)/1.25 var(--app-font-display);
    letter-spacing: -0.015em;
  }

  .projeto-link {
    justify-self: start;
    color: var(--brand-strong);
    font: 600 var(--text-size-xs) var(--app-font-display);
    text-decoration: none;
  }

  .projeto-link:hover {
    text-decoration: underline;
  }

  .card-rate {
    flex: 0 0 auto;
  }

  .card-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .descricao {
    margin: 0;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    line-height: 1.55;
  }

  .desafio {
    display: grid;
    gap: 0.25rem;
    border-left: 2px solid var(--brand);
    padding-left: 0.75rem;
  }

  .desafio h3 {
    margin: 0;
    color: var(--text-strong);
    font: 600 var(--text-size-xs) var(--app-font-display);
  }

  .desafio p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
    white-space: pre-line;
  }

  .card-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem 1rem;
    border-top: 1px solid var(--divider-hairline);
    padding-top: 0.75rem;
  }

  .footer-status {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  .footer-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.65rem;
  }

  .state-note {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .candidatura-form {
    display: grid;
    gap: 0.6rem;
    flex: 1 1 100%;
    padding-top: 0.4rem;
  }

  .field {
    display: grid;
    gap: 0.3rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .field textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    padding: 0.55rem 0.75rem;
    background: var(--surface-input);
    color: var(--text-strong);
    font: 500 var(--text-size-sm) var(--app-font-body);
    resize: vertical;
  }

  .field textarea:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .apply-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    min-height: 2.25rem;
    padding: 0.45rem 0.85rem;
    font: 600 var(--text-size-xs) var(--app-font-display);
    text-decoration: none;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .btn:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .btn.default {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.default:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .btn.secondary {
    border-color: var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .btn.secondary:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .card-link {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-display);
    text-decoration: none;
  }

  .card-link:hover {
    color: var(--text-strong);
    text-decoration: underline;
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.5rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1.5rem;
    background: var(--surface-card);
  }

  .empty-state h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg) var(--app-font-display);
  }

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  @media (max-width: 600px) {
    .card-head {
      grid-template-columns: auto minmax(0, 1fr);
    }

    .card-rate {
      grid-column: 1 / -1;
    }
  }
</style>
