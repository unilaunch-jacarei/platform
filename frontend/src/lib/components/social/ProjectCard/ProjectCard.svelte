<script lang="ts">
  import type { Snippet } from "svelte";
  import Avatar from "../Avatar/Avatar.svelte";
  import Chip from "../Chip/Chip.svelte";

  type ProjectCardProps = {
    title: string;
    description?: string;
    /** Estado do Projeto (contratando | em andamento | concluído). */
    status?: string;
    statusTone?: "neutral" | "brand" | "success" | "warning" | "info";
    progress?: number;
    members?: string[];
    href?: string;
    class?: string;
    children?: Snippet;
  };

  let {
    title,
    description,
    status = "em andamento",
    statusTone = "brand",
    progress = 0,
    members = [],
    href,
    class: className = "",
    children
  }: ProjectCardProps = $props();
</script>

<article class="project-card {className}">
  <header>
    <div class="title-row">
      <h3>{title}</h3>
      <Chip tone={statusTone}>{status}</Chip>
    </div>
    {#if description}<p class="description">{description}</p>{/if}
  </header>

  {#if progress > 0}
    <div class="progress" aria-label={`Progresso: ${progress}%`}>
      <div class="track"><i style={`width: ${progress}%`}></i></div>
      <strong>{progress}%</strong>
    </div>
  {/if}

  <footer>
    {#if members.length > 0}
      <div class="members" aria-label="Membros do Projeto">
        {#each members as member (member)}
          <Avatar name={member} size="sm" />
        {/each}
      </div>
    {/if}
    {#if href}
      <a class="open" href={href}>Abrir projeto <span aria-hidden="true">→</span></a>
    {/if}
    {@render children?.()}
  </footer>
</article>

<style>
  .project-card {
    display: flex;
    flex-direction: column;
    gap: 0.75rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1rem;
    background: var(--card);
    color: var(--card-foreground);
    box-shadow: var(--shadow-card);
    transition:
      border-color 0.15s,
      box-shadow 0.15s;
  }

  .project-card:hover {
    border-color: var(--border-strong);
    box-shadow: var(--shadow-card-hover);
  }

  .title-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
  }

  h3 {
    margin: 0;
    color: var(--text-strong);
    font: 800 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .description {
    margin: 0.3rem 0 0;
    color: var(--text-muted);
    font-size: 0.78rem;
    line-height: 1.5;
  }

  .progress {
    display: flex;
    align-items: center;
    gap: 0.6rem;
  }

  .track {
    flex: 1 1 auto;
    height: 0.4rem;
    overflow: hidden;
    border-radius: 1rem;
    background: var(--project-progress-track);
  }

  .track i {
    display: block;
    height: 100%;
    background: var(--project-progress-bar);
  }

  .progress strong {
    color: var(--project-progress-fg);
    font-size: 0.78rem;
  }

  footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .members {
    display: flex;
  }

  .members > :global(.avatar) {
    margin-left: -0.4rem;
    border: 2px solid var(--card);
  }

  .members > :global(.avatar):first-child {
    margin-left: 0;
  }

  .open {
    color: var(--brand-strong);
    font: 700 0.74rem var(--app-font-display);
    text-decoration: none;
  }

  .open:hover {
    text-decoration: underline;
  }
</style>
