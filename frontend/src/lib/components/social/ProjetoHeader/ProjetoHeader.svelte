<script lang="ts">
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import { formatCicloJornada, projectMemberRoleLabel, type ProjetoResumo } from "#lib/projeto.ts";
  import { sectionTabHref } from "#lib/shell.ts";

  type ProjetoHeaderProps = {
    projeto: ProjetoResumo;
    /** Seção do Projeto aberta agora: só Quadro e Métricas existem. */
    active: "quadro" | "metricas";
    /** Papel por Projeto do participante (owner/admin/member/viewer). */
    role: string | null;
  };

  let { projeto, active, role }: ProjetoHeaderProps = $props();

  let ciclo = $derived(formatCicloJornada(projeto.state));
  let roleLabel = $derived(
    role === "owner" || role === "admin" || role === "member" || role === "viewer"
      ? projectMemberRoleLabel(role)
      : null
  );
  let tabItems = $derived([
    { key: "quadro" as const, label: "Quadro", href: sectionTabHref(projeto.id, "quadro") },
    { key: "metricas" as const, label: "Métricas", href: sectionTabHref(projeto.id, "metricas") }
  ]);
</script>

<header class="project-header">
  <div class="project-identity">
    <p class="eyebrow">
      <a href="/">Início</a> <span aria-hidden="true">/</span> Projeto
    </p>
    <div class="title-row">
      <h1>{projeto.title}</h1>
      <Chip
        tone={ciclo.tone}
        class="estado"
        aria-label={`Estado do Projeto: ${ciclo.label}`}
        title={`Estado do Projeto: ${ciclo.label}`}
      >
        {ciclo.label}
      </Chip>
    </div>
    {#if projeto.description}
      <p class="description">{projeto.description}</p>
    {/if}
    <div class="progress-row" aria-label={`Progresso do Projeto: ${projeto.progress}%`}>
      <div class="progress-track" aria-hidden="true">
        <i style={`width: ${projeto.progress}%`}></i>
      </div>
      <span class="progress-value">{projeto.progress}%</span>
      <span class="progress-caption">
        {projeto.doneCount} de {projeto.taskCount} Tarefas entregues
      </span>
    </div>
    {#if roleLabel}
      <p class="role-line">
        Você participa como <strong>{roleLabel}</strong>.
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
        {item.label}
      </a>
    {/each}
  </nav>
</header>

<style>
  .project-header {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .project-identity {
    display: grid;
    gap: 0.3rem;
    min-width: 0;
  }

  .eyebrow {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .eyebrow a {
    color: var(--text-muted);
    text-decoration: none;
  }

  .title-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.625rem/1.2 var(--app-font-display);
    letter-spacing: -0.025em;
  }

  .description {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .progress-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
  }

  .progress-track {
    width: 10rem;
    height: 0.4rem;
    overflow: hidden;
    border-radius: 1rem;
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
    font: 800 0.82rem var(--app-font-display);
  }

  .progress-caption,
  .role-line {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.74rem;
  }

  .role-line strong {
    color: var(--text-body);
  }

  .section-tabs {
    display: inline-flex;
    gap: 0.25rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.2rem;
    background: var(--surface-panel);
  }

  .tab {
    display: inline-flex;
    align-items: center;
    min-height: 2.25rem;
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.75rem;
    color: var(--text-muted);
    font: 700 0.76rem var(--app-font-display);
    text-decoration: none;
  }

  .tab:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .tab.active {
    background: var(--rail-active);
    color: var(--rail-active-fg);
  }
</style>
