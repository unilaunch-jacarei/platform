<script lang="ts">
  import type { PageData } from './$types';

  let { data }: { data: PageData } = $props();
</script>

<svelte:head>
  <title>Auditoria de Evidências | UniLaunch</title>
  <meta
    name="description"
    content="Consulta excepcional das Evidências pelo Moderador na UniLaunch."
  />
</svelte:head>

<main class="auditoria-page">
  <header class="page-header">
    <p class="eyebrow">Moderador</p>
    <h1>Auditoria de Evidências</h1>
    <p class="subtitle">
      As Evidências capturadas pelo Companion são referência de Auditoria e não aparecem na
      interface comum de Projetos. Esta consulta fica restrita ao Moderador.
    </p>
  </header>

  <section class="empty-state">
    <h2>Consulta em construção</h2>
    <p>
      A listagem de Evidências para Auditoria será completada no ticket de Auditoria (#181).
      Nenhuma imagem é exibida fora desta plataforma até então.
    </p>
    {#if data.isSuperuser}
      <p class="note">Seu papel de Moderador está confirmado.</p>
    {/if}
  </section>
</main>

<style>
  .auditoria-page {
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
    max-width: 40rem;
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

  .note {
    color: var(--state-success);
    font-weight: 700;
  }
</style>
