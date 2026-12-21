<script lang="ts">
  import type { PageData } from './$types';

  let { data }: { data: PageData } = $props();
</script>

<svelte:head>
  <title>Oportunidades | UniLaunch</title>
  <meta name="description" content="Vagas em Contratação nos Projetos da UniLaunch." />
</svelte:head>

<main class="oportunidades-page">
  <header class="page-header">
    <p class="eyebrow">Vitrine de Vagas</p>
    <h1>Oportunidades</h1>
    <p class="subtitle">
      Vagas abertas em Projetos em Contratação: quantidade de pessoas, pagamento por hora,
      desafio, prazo e Constraints.
    </p>
  </header>

  <section class="empty-state">
    <h2>Nenhuma Vaga publicada ainda</h2>
    <p>
      Quando um Gerente lançar um Projeto em Contratação com Vagas, elas aparecem aqui para
      Candidatura. Por enquanto, a vitrine está vazia — sem exemplos fictícios.
    </p>
    {#if data.projetoSelecionado}
      <a class="context-link" href={`/projetos/${data.projetoSelecionado}`}>
        Voltar para o Projeto
      </a>
    {/if}
  </section>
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
    font: 800 1.45rem var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .subtitle {
    margin: 0;
    max-width: 38rem;
    color: var(--text-muted);
    font-size: 0.8rem;
    line-height: 1.5;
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

  .context-link {
    color: var(--brand-strong);
    font: 700 0.74rem var(--app-font-display);
    text-decoration: none;
  }

  .context-link:hover {
    text-decoration: underline;
  }
</style>
