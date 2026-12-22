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
  import { indexPresencaPorUsuario } from "#lib/presenca.ts";
  import {
    buildPresencaHeartbeat,
    isShellRoute,
    projectIdFromPath,
    sectionFromPath,
    type ShellSection
  } from "#lib/shell.ts";
  import type { ConexoesResumo } from "#lib/conexoes.ts";
  import type { LayoutData } from "./$types";
  import "#lib/styles/globals.css";

  let { children, data }: { children: Snippet; data: LayoutData } = $props();

  onMount(() => {
    initTheme();
  });

  let pathname = $derived(page.url.pathname);
  let section = $derived<ShellSection>(sectionFromPath(pathname));
  let isShell = $derived(data.userId !== null && data.user !== null && isShellRoute(pathname));

  let shellUser = $derived.by(() => {
    if (!data.user) return null;
    return {
      nome: data.user.nome ?? "",
      email: data.user.email ?? "",
      papelConta: parsePapelConta(data.user.papel_conta),
      isSuperuser: data.user.is_superuser === true
    };
  });

  let activeBoardId = $derived(
    section === "oportunidades"
      ? data.projetos.find((project) => project.id === page.url.searchParams.get("projeto"))?.id ?? null
      : projectIdFromPath(pathname)
  );

  let activeProjeto = $derived(
    activeBoardId
      ? (data.projetoShell?.boardId === activeBoardId ? data.projetoShell : null)
      : null
  );

  // Direito no Início/Oportunidades: Ativos agora. No Projeto: Time do projeto e pulso.
  // Perfil, Pessoas e Auditoria ficam sem coluna direita (sem coluna fantasma).
  let rightMode = $derived.by<"ativos" | "time" | null>(() => {
    if (section === "inicio" || section === "oportunidades") return "ativos";
    if (section === "projeto" || section === "quadro" || section === "metricas") {
      return activeProjeto ? "time" : null;
    }
    return null;
  });

  let conexoesShell = $derived<ConexoesResumo>(
    data.conexoesResumo ?? {
      seguindo: data.conexoes ?? [],
      seguidores: [],
      colegas: []
    }
  );

  let presencasIndex = $derived(indexPresencaPorUsuario(data.presencas ?? []));

  // Heartbeat leve de Presença ao vivo na navegação e a cada 2 minutos
  // enquanto a aba estiver visível.
  $effect(() => {
    if (!isShell) return;
    const payload = buildPresencaHeartbeat({
      pathname,
      activePonto: data.activePonto
    });

    const sendPing = () => {
      if (document.visibilityState !== "visible") return;
      void fetch("/api/presenca/ping", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(payload)
      }).catch(() => {
        // Heartbeat é best-effort.
      });
    };

    sendPing();
    const interval = window.setInterval(sendPing, 120_000);
    const onVisibility = () => {
      if (document.visibilityState === "visible") sendPing();
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      window.clearInterval(interval);
      document.removeEventListener("visibilitychange", onVisibility);
    };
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
  <a class="skip-link" href="#conteudo">Pular para o conteúdo</a>

  <div
    class="shell"
    data-section={section}
    class:in-project={!!activeBoardId}
    data-has-right={rightMode !== null ? "true" : "false"}
  >
    <Rail
      user={shellUser}
      projetos={data.projetos}
      {activeBoardId}
      activePonto={data.activePonto}
      {section}
      {pathname}
      creditosSaldo={data.creditosSaldo}
    />

    <div class="mobile-chrome">
      <MobileBar
        user={shellUser}
        projetos={data.projetos}
        {activeBoardId}
        activePonto={data.activePonto}
        {section}
        {pathname}
        creditosSaldo={data.creditosSaldo}
      />
    </div>

    <main class="shell-main" id="conteudo">
      {@render children()}
    </main>

    {#if rightMode === "ativos"}
      <div class="shell-right">
        <AtivosAgora
          conexoes={conexoesShell}
          {section}
          presencas={data.presencas}
        />
      </div>
    {:else if rightMode === "time" && activeProjeto}
      <div class="shell-right">
        <TimePulso
          projeto={activeProjeto.projeto}
          vinculos={activeProjeto.vinculos}
          currentUserId={data.userId}
          presencas={presencasIndex}
        />
      </div>
    {/if}
  </div>
{:else}
  {@render children()}
{/if}

<style>
  .skip-link {
    position: fixed;
    top: -100%;
    left: 1rem;
    z-index: 60;
    padding: 0.6rem 1rem;
    border-radius: var(--app-radius-sm);
    background: var(--brand);
    color: var(--brand-fg);
    font: 700 0.85rem var(--app-font-display);
    text-decoration: none;
    box-shadow: var(--shadow-popover);
  }

  .skip-link:focus {
    top: 0.75rem;
    outline: none;
    box-shadow: var(--focus-ring), var(--shadow-popover);
  }

  .shell.in-project {
    --nav-width: 18rem;
  }

  .shell {
    --nav-width: 4.5rem;
    display: grid;
    grid-template-columns: var(--nav-width) minmax(0, 1fr) 18.5rem;
    min-height: 100vh;
    background: var(--surface-page);
    color: var(--text-body);
  }

  /* Sem painel direito (Perfil, Pessoas, Badges, Loja, Auditoria): ocupa toda a área restante. */
  .shell[data-has-right="false"] {
    grid-template-columns: var(--nav-width) minmax(0, 1fr);
  }

  .mobile-chrome {
    display: none;
  }

  .shell-main {
    min-width: 0;
    padding: 1.25rem 1.75rem 2.5rem;
  }

  .shell[data-section="inicio"] .shell-main {
    padding: 0;
  }

  .shell[data-has-right="true"] .shell-main {
    border-right: 1px solid var(--divider-hairline);
  }

  .shell-right {
    position: sticky;
    top: 0;
    height: 100vh;
    box-sizing: border-box;
    overflow-y: auto;
    padding: 1.5rem 1.25rem;
    background: var(--surface-panel);
  }

  /* No Quadro, dá prioridade à largura das colunas ocultando o rail direito em notebooks. */
  @media (max-width: 1280px) {
    .shell[data-section="quadro"] {
      grid-template-columns: var(--nav-width) minmax(0, 1fr);
    }

    .shell[data-section="quadro"] .shell-main {
      border-right: 0;
    }

    .shell[data-section="quadro"] .shell-right {
      display: none;
    }
  }

  @media (max-width: 1100px) {
    .shell,
    .shell[data-has-right="false"] {
      grid-template-columns: var(--nav-width) minmax(0, 1fr);
    }

    .shell-main,
    .shell[data-has-right="true"] .shell-main {
      border-right: 0;
    }

    .shell-right {
      display: none;
    }
  }

  @media (max-width: 900px) {
    .shell,
    .shell[data-has-right="false"],
    .shell[data-section="quadro"] {
      /* Altura do cabeçalho móvel e deslocamento das barras de abas fixas. */
      --mobile-header-height: calc(3.65rem + 1px);
      display: block;
      padding-bottom: calc(4.25rem + env(safe-area-inset-bottom, 0));
      scroll-padding-bottom: 4.75rem;
    }

    .mobile-chrome {
      display: contents;
    }

    .shell-main {
      padding: 1rem 0.9rem 1.5rem;
    }
  }
</style>
