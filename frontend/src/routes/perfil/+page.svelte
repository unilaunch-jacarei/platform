<script lang="ts">
  import type { ActionData, PageData } from './$types';
  import PerfilView from '#lib/components/social/PerfilView/PerfilView.svelte';

  let { data, form }: { data: PageData; form: ActionData } = $props();
</script>

<svelte:head>
  <title>Currículo Vivo | UniLaunch</title>
  <meta name="description" content="Seu Currículo Vivo na UniLaunch." />
</svelte:head>

{#if data.unavailable}
  <section class="perfil-fallback">
    <h1>Não foi possível carregar</h1>
    <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
  </section>
{:else if !data.perfil}
  <section class="perfil-fallback">
    <h1>Dados indisponíveis</h1>
    <p>Não foi possível carregar seu Currículo Vivo agora.</p>
  </section>
{:else}
  <PerfilView
    perfil={data.perfil}
    aba={data.aba}
    basePath="/perfil"
    isSelf={true}
    email={data.email}
    conexoes={data.conexoes}
    historicoPublicacoes={data.historicoPublicacoes}
    paginaPublicacoes={data.paginaPublicacoes}
    projetos={data.projetos ?? []}
    publicacaoCriada={data.publicacaoCriada ?? false}
    rascunhoPublicacao={form?.draft ? { ...form.draft, error: form.error } : null}
    form={form?.draft ? null : form}
  />
{/if}

<style>
  .perfil-fallback {
    max-width: 42rem;
    margin: 2rem auto;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1.5rem;
  }

  .perfil-fallback h1 {
    margin: 0 0 0.4rem;
    color: var(--text-strong);
    font: 700 1.2rem/1.3 var(--app-font-display);
  }

  .perfil-fallback p {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }
</style>
