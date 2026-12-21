<script lang="ts">
  import type { Snippet } from "svelte";
  import Icon, { type IconName } from "#lib/components/atoms/Icon/Icon.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import { formatCicloJornada, projectMemberRoleLabel, type ProjetoResumo } from "#lib/projeto.ts";
  import { sectionTabHref } from "#lib/shell.ts";

  type ProjetoHeaderProps = {
    projeto: ProjetoResumo;
    /** Seção do Projeto aberta agora: Quadro ou Métricas. */
    active: "quadro" | "metricas";
    /** Papel por Projeto do participante (owner/admin/member/viewer). */
    role: string | null;
    /** Ação opcional exibida na linha de cabeçalho (ex.: controle compacto de Ponto). */
    actions?: Snippet;
  };

  let { projeto, active, role, actions }: ProjetoHeaderProps = $props();

  let ciclo = $derived(formatCicloJornada(projeto.state));
  let roleLabel = $derived(
    role === "owner" || role === "admin" || role === "member" || role === "viewer"
      ? projectMemberRoleLabel(role)
      : null
  );
  let tabItems = $derived<{ key: "quadro" | "metricas"; label: string; icon: IconName; href: string }[]>([
    { key: "quadro", label: "Quadro", icon: "board", href: sectionTabHref(projeto.id, "quadro") },
    { key: "metricas", label: "Métricas", icon: "chart", href: sectionTabHref(projeto.id, "metricas") }
  ]);
</script>

<header class="project-header">
  <div class="header-top">
    <div class="project-identity">
      <nav class="breadcrumb" aria-label="Caminho">
        <a href="/">Início</a>
        <Icon name="chevron-right" size={14} />
        <span aria-current="false">Projeto</span>
      </nav>
      <div class="title-row">
        <h1>{projeto.title}</h1>
        <Chip
          tone={ciclo.tone}
          aria-label={`Estado do Projeto: ${ciclo.label}`}
          title={`Estado do Projeto: ${ciclo.label}`}
        >
          {ciclo.label}
        </Chip>
      </div>
      {#if projeto.description}
        <p class="description">{projeto.description}</p>
      {/if}
    </div>

    {#if actions}
      <div class="header-actions">
        {@render actions()}
      </div>
    {/if}
  </div>

  <div class="header-bar">
    <div class="meta-group">
      <div class="progress-row" aria-label={`Progresso do Projeto: ${projeto.progress}%`}>
        <div class="progress-track" aria-hidden="true">
          <i style={`width: ${projeto.progress}%`}></i>
        </div>
        <span class="progress-value tabular-nums">{projeto.progress}%</span>
        <span class="progress-caption tabular-nums">
          {projeto.doneCount} de {projeto.taskCount} Tarefas entregues
        </span>
      </div>
      {#if roleLabel}
        <p class="role-line">
          Você participa como <strong>{roleLabel}</strong>
        </p>
      {/if}
    </div>

    <nav class="section-tabs" aria-label="Seções do Projeto">
      {#each tabItems as item (item.key)}
        <a
          href={item.href}
          class="tab"
          class:active={active === item.key}
          aria-current={active === item.key ? "page" : undefined}
        >
          <Icon name={item.icon} size={16} />
          <span>{item.label}</span>
        </a>
      {/each}
    </nav>
  </div>
</header>

<style>
  .project-header {
    display: grid;
    gap: 0.9rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid var(--divider-hairline);
  }

  .header-top {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.85rem 1.25rem;
  }

  .project-identity {
    display: grid;
    gap: 0.35rem;
    min-width: 0;
    flex: 1 1 18rem;
  }

  .breadcrumb {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    color: var(--text-subtle);
    font: 500 var(--text-size-xs) var(--app-font-body);
  }

  .breadcrumb a {
    color: var(--text-muted);
    text-decoration: none;
  }

  .breadcrumb a:hover {
    color: var(--text-strong);
    text-decoration: underline;
  }

  .breadcrumb a:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
    border-radius: var(--app-radius-xs);
  }

  .title-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.65rem;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 var(--text-size-2xl)/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
    text-wrap: balance;
  }

  .description {
    margin: 0;
    max-width: 44rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  .header-actions {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.5rem;
    flex: 0 0 auto;
  }

  .header-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem 1rem;
  }

  .meta-group {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem 1.25rem;
    min-width: 0;
  }

  .progress-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
  }

  .progress-track {
    width: 9rem;
    height: 0.42rem;
    overflow: hidden;
    border-radius: 999px;
    background: var(--project-progress-track);
  }

  .progress-track i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--project-progress-bar);
  }

  .progress-value {
    color: var(--project-progress-fg);
    font: 700 var(--text-size-sm) var(--app-font-display);
  }

  .progress-caption,
  .role-line {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .role-line strong {
    color: var(--text-body);
    font-weight: 600;
  }

  .section-tabs {
    display: inline-flex;
    gap: 0.2rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.2rem;
    background: var(--surface-panel);
  }

  .tab {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    min-height: 2.25rem;
    border-radius: var(--app-radius-sm);
    padding: 0.35rem 0.8rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm) var(--app-font-display);
    text-decoration: none;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .tab:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .tab:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .tab.active {
    background: var(--rail-active);
    color: var(--rail-active-fg);
  }
</style>
