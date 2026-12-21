<script lang="ts">
  import type { PageData } from './$types';
  import PerfilView from '#lib/components/social/PerfilView/PerfilView.svelte';

  let { data, form }: { data: PageData; form: { message?: string; error?: string } | null } =
    $props();
  let nome = $derived(data.perfil?.nome?.trim() || 'Participante');
</script>

<svelte:head>
  <title>{nome} | UniLaunch</title>
  <meta name="description" content={`Currículo Vivo de ${nome} na UniLaunch.`} />
</svelte:head>

{#if data.unavailable || !data.perfil}
  <section class="perfil-fallback">
    <h1>Não foi possível carregar</h1>
    <p>O Currículo Vivo deste participante está indisponível no momento.</p>
  </section>
{:else}
  <PerfilView
    perfil={data.perfil}
    aba={data.aba}
    basePath={`/pessoas/${data.perfil.id}`}
    isSelf={data.isSelf}
    email={null}
    {form}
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
