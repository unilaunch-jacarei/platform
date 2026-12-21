<script lang="ts">
  import { enhance } from "$app/forms";
  import type { PageData } from "./$types";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import {
    candidaturaForVaga,
    formatPagamentoPorHora,
    formatPrazoDias,
    formatQuantidadePessoas,
    type Vaga
  } from "#lib/vagas.ts";

  let { data, form }: { data: PageData; form: { message?: string; error?: string; vagaId?: string | null } | null } = $props();

  let isDesenvolvedor = $derived(data.papelConta === "desenvolvedor");
  let isGerente = $derived(data.papelConta === "gerente");
  let vagas = $derived(data.vagas ?? []);
  let minhasCandidaturas = $derived(data.minhasCandidaturas ?? []);

  // Vaga filtrada pelo Projeto do contexto (`?projeto=`), se houver.
  let vagasVisiveis = $derived(
    data.projetoSelecionado
      ? vagas.filter((vaga) => vaga.boardId === data.projetoSelecionado)
      : vagas
  );

  function stateFor(vaga: Vaga) {
    return candidaturaForVaga(minhasCandidaturas, vaga.id);
  }

  function projetoHref(vaga: Vaga): string {
    return `/projetos/${encodeURIComponent(vaga.boardId)}`;
  }
</script>

<svelte:head>
  <title>Oportunidades | UniLaunch</title>
  <meta name="description" content="Vagas em Contratação nos Projetos da UniLaunch." />
</svelte:head>

<main class="oportunidades-page reading-column">
  <header class="page-header">
    <p class="eyebrow">Vitrine de Vagas</p>
    <h1>Oportunidades</h1>
    <p class="subtitle">
      Vagas abertas em Projetos em Contratação: quantidade de pessoas, pagamento por hora,
      desafio, prazo e Constraints. Cada card leva ao Projeto.
    </p>
  </header>

  {#if form?.error}
    <p class="feedback error" role="alert">{form.error}</p>
  {:else if form?.message}
    <p class="feedback success" role="status">{form.message}</p>
  {/if}

  {#if data.projetoSelecionado}
    <a class="context-link" href={`/projetos/${encodeURIComponent(data.projetoSelecionado)}`}>
      Voltar para o Projeto
    </a>
  {/if}

  {#if data.unavailable}
    <section class="empty-state">
      <h2>Não foi possível carregar as Vagas</h2>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if vagasVisiveis.length === 0}
    <section class="empty-state">
      <h2>Nenhuma Vaga publicada ainda</h2>
      <p>
        Quando um Gerente lançar um Projeto em Contratação com Vagas, elas aparecem aqui para
        Candidatura. Por enquanto, a vitrine está vazia — sem exemplos fictícios.
      </p>
    </section>
  {:else}
    <ul class="vaga-list">
      {#each vagasVisiveis as vaga (vaga.id)}
        {@const estado = stateFor(vaga)}
        <li class="vaga-card">
          <div class="card-head">
            <div class="title-block">
              <h2>{vaga.titulo}</h2>
              {#if vaga.board}
                <a class="projeto-link" href={projetoHref(vaga)}>
                  Projeto: {vaga.board.title}
                </a>
              {/if}
            </div>
            <div class="card-chips">
              <Chip tone="neutral">{formatQuantidadePessoas(vaga.quantidadePessoas)}</Chip>
              <Chip tone="brand">{formatPagamentoPorHora(vaga.pagamentoPorHora)}</Chip>
              {#if formatPrazoDias(vaga.prazoDias)}
                <Chip tone="info">Prazo: {formatPrazoDias(vaga.prazoDias)}</Chip>
              {/if}
            </div>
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

          {#if vaga.constraint}
            <div class="constraint-row" aria-label="Constraints da Vaga">
              <span class="constraint-label">Constraints</span>
              <Chip tone="warning">{vaga.constraint.rotulo}</Chip>
            </div>
          {:else}
            <p class="sem-constraint">Sem Constraints informadas nesta Vaga.</p>
          {/if}

          <footer class="card-footer">
            {#if estado.state === "candidatado"}
              <Chip tone="warning">Você já se candidatou</Chip>
              <p class="state-note">
                Candidatura enviada. O Gerente do Projeto vai analisar e selecionar o time.
              </p>
              <form
                method="POST"
                action="?/retirar"
                use:enhance
                class="inline-form"
              >
                <input type="hidden" name="candidatura_id" value={estado.candidatura.id} />
                <button type="submit" class="btn secondary">Retirar candidatura</button>
              </form>
            {:else if estado.state === "selecionada"}
              <Chip tone="success">Selecionado</Chip>
              <p class="state-note">
                Parabéns! Você foi selecionado e já é Membro deste Projeto.
              </p>
              <a class="btn default" href={projetoHref(vaga)}>Abrir Projeto</a>
            {:else if estado.state === "rejeitada"}
              <Chip tone="danger">Não selecionado</Chip>
              <p class="state-note">
                Sua Candidatura não foi selecionada desta vez. Fique de olho nas próximas Vagas.
              </p>
            {:else if isDesenvolvedor}
              <form
                method="POST"
                action="?/candidatar"
                use:enhance
                class="candidatura-form"
              >
                <input type="hidden" name="vaga_id" value={vaga.id} />
                <label class="field">
                  <span>Mensagem para o Gerente (opcional)</span>
                  <textarea name="mensagem" rows="2" maxlength="2000" placeholder="Conte por que você quer participar"></textarea>
                </label>
                <button type="submit" class="btn default">Quero participar</button>
              </form>
            {:else if isGerente}
              <a class="btn default" href={projetoHref(vaga)}>Ver candidatos em Métricas</a>
            {:else}
              <p class="state-note">
                Apenas Desenvolvedores podem se candidatar a Vagas.
              </p>
            {/if}
            {#if vaga.board}
              <a class="card-link" href={projetoHref(vaga)}>Ir para o Projeto →</a>
            {/if}
          </footer>
        </li>
      {/each}
    </ul>
  {/if}
</main>

<style>
  .oportunidades-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
  }

  .page-header {
    display: grid;
    gap: 0.25rem;
  }

  .eyebrow {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.625rem/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
  }

  .subtitle {
    margin: 0;
    max-width: 38rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
  }

  .context-link {
    color: var(--brand-strong);
    font: 700 0.74rem var(--app-font-display);
    text-decoration: none;
  }

  .context-link:hover {
    text-decoration: underline;
  }

  .feedback {
    margin: 0;
    border-radius: var(--app-radius-md);
    padding: 0.6rem 0.75rem;
    font-size: 0.76rem;
    font-weight: 600;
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
    gap: 0.85rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .vaga-card {
    display: grid;
    gap: 0.65rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 1rem;
    background: var(--surface-card);
  }

  .card-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.6rem;
  }

  .title-block {
    display: grid;
    gap: 0.15rem;
    min-width: 0;
  }

  .title-block h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .projeto-link {
    color: var(--brand-strong);
    font: 700 0.72rem var(--app-font-display);
    text-decoration: none;
  }

  .projeto-link:hover {
    text-decoration: underline;
  }

  .card-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  .descricao {
    margin: 0;
    color: var(--text-body);
    font-size: 0.78rem;
    line-height: 1.5;
  }

  .desafio {
    display: grid;
    gap: 0.2rem;
    border-left: 2px solid var(--brand);
    padding-left: 0.6rem;
  }

  .desafio h3 {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.62rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .desafio p {
    margin: 0;
    color: var(--text-body);
    font-size: 0.78rem;
    line-height: 1.5;
    white-space: pre-line;
  }

  .constraint-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .constraint-label {
    color: var(--text-subtle);
    font: 700 0.62rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .sem-constraint {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.74rem;
  }

  .card-footer {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    border-top: 1px solid var(--border-subtle);
    padding-top: 0.6rem;
  }

  .state-note {
    margin: 0;
    flex: 1 1 16rem;
    color: var(--text-muted);
    font-size: 0.74rem;
    line-height: 1.4;
  }

  .candidatura-form {
    display: grid;
    gap: 0.45rem;
    flex: 1 1 100%;
  }

  .field {
    display: grid;
    gap: 0.25rem;
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .field textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.6rem;
    background: var(--surface-input);
    color: var(--text-body);
    font: inherit;
    font-size: 0.76rem;
  }

  .field textarea:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .inline-form {
    display: inline-flex;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    min-height: 2.25rem;
    padding: 0.45rem 0.75rem;
    font: 700 0.74rem var(--app-font-display);
    text-decoration: none;
    cursor: pointer;
  }

  .btn.default {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.default:hover {
    background: var(--brand-strong);
  }

  .btn.secondary {
    border-color: var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .btn.secondary:hover {
    background: var(--surface-hover);
  }

  .btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .card-link {
    color: var(--text-muted);
    font: 700 0.72rem var(--app-font-display);
    text-decoration: none;
  }

  .card-link:hover {
    color: var(--text-strong);
    text-decoration: underline;
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.4rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 1.1rem;
    background: var(--surface-card);
  }

  .empty-state h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
  }
</style>
