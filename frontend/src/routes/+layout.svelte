<script lang="ts">
  import type { Snippet } from "svelte";
  import { onMount } from "svelte";
  import { page } from "$app/state";
  import favicon from "#lib/assets/favicon.svg";
  import MobileBar from "#lib/components/shell/MobileBar.svelte";
  import Rail from "#lib/components/shell/Rail.svelte";
  import AtivosAgora from "#lib/components/shell/AtivosAgora.svelte";
  import TimePulso from "#lib/components/shell/TimePulso.svelte";
  import { initTheme } from "#lib/theme.ts";
  import { parsePapelConta } from "#lib/papel-conta.ts";
  import { sectionFromPath, type ShellSection } from "#lib/shell.ts";
  import type { ConexoesResumo } from "#lib/conexoes.ts";
  import type { LayoutData } from "./$types";
  import "#lib/styles/globals.css";

  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  onMount(() => {
    initTheme();
  });

  let section = $derived<ShellSection>(sectionFromPath(page.url.pathname));
  let isShell = $derived(data.userId !== null && data.user !== null);

  let shellUser = $derived.by(() => {
    if (!data.user) return null;
    return {
      nome: data.user.nome ?? "",
      email: data.user.email ?? "",
      papelConta: parsePapelConta(data.user.papel_conta),
      isSuperuser: data.user.is_superuser === true
    };
  });

  let activeBoardId = $derived.by(() => {
    const match = /^\/projetos\/([^/]+)/.exec(page.url.pathname);
    return match ? decodeURIComponent(match[1]) : null;
  });

  let activeProjeto = $derived(
    activeBoardId
      ? (data.projetoShell?.boardId === activeBoardId ? data.projetoShell : null)
      : null
  );

  // Direito no Início: Ativos agora (estados neutros). No Projeto: Time do projeto e pulso.
  let rightMode = $derived.by<"ativos" | "time" | null>(() => {
    if (section === "inicio" || section === "oportunidades") return "ativos";
    if (section === "projeto" || section === "quadro" || section === "metricas") {
      return activeProjeto ? "time" : null;
    }
    return null;
  });

  // conexoes = seguindo + seguidores + colegas (o backend separa; Ativos agora
  // deduplica). Sem presença de terceiros, os estados ficam neutros.
  let conexoesShell = $derived<ConexoesResumo>({
    seguindo: data.conexoes ?? [],
    seguidores: [],
    colegas: []
  });

</script>

<svelte:head>
  <link rel="icon" href={favicon} />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link
    rel="preconnect"
    href="https://fonts.gstatic.com"
    crossorigin="anonymous"
  />
  <link
    rel="stylesheet"
    href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap"
  />
</svelte:head>

{#if isShell && shellUser}
  <div class="shell" data-section={section}>
    <Rail
      user={shellUser}
      projetos={data.projetos}
      {activeBoardId}
      activePonto={data.activePonto}
      {section}
      pathname={page.url.pathname}
      presenca={data.presenca}
    />

    <main class="shell-main" id="conteudo">
      {@render children()}
    </main>

    {#if rightMode === "ativos"}
      <div class="shell-right">
        <AtivosAgora conexoes={conexoesShell} {section} />
      </div>
    {:else if rightMode === "time" && activeProjeto}
      <div class="shell-right">
        <TimePulso
          projeto={activeProjeto.projeto}
          vinculos={activeProjeto.vinculos}
          currentUserId={data.userId}
        />
      </div>
    {/if}

    <MobileBar
      user={shellUser}
      projetos={data.projetos}
      {activeBoardId}
      activePonto={data.activePonto}
      {section}
      pathname={page.url.pathname}
      presenca={data.presenca}
    />
  </div>
{:else}
  {@render children()}
{/if}

<style>
  .shell {
    display: grid;
    grid-template-columns: 15.5rem minmax(0, 1fr) 18rem;
    min-height: 100vh;
    background: var(--background);
    color: var(--foreground);
  }

  .shell-main {
    min-width: 0;
    padding: 1.5rem 1.75rem 2.5rem;
  }

  /* Padding horizontal simétrico e alinhado à borda da coluna central. */
  .shell-right {
    position: sticky;
    top: 0;
    height: 100vh;
    box-sizing: border-box;
    overflow-y: auto;
    padding: 1.5rem 1.25rem 1.5rem 0.75rem;
  }

  @media (max-width: 1100px) {
    .shell {
      grid-template-columns: 15.5rem minmax(0, 1fr);
    }

    .shell-right {
      display: none;
    }
  }

  @media (max-width: 900px) {
    .shell {
      display: block;
      padding-bottom: 4.5rem;
    }

    .shell-main {
      padding: 1.1rem 1rem 1.5rem;
    }
  }
</style>
