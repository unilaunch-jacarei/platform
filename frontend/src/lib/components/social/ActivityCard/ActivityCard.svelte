<script lang="ts">
  import Avatar from "../Avatar/Avatar.svelte";
  import Chip from "../Chip/Chip.svelte";

  type ActivityCardProps = {
    /** Nome de quem gerou a Atividade. */
    actor: string;
    /** Ação (ex.: "concluiu a Tarefa"). */
    action: string;
    /** Entidade/alvo da ação (ex.: "Configurar deploy"). */
    target: string;
    /** Rótulo da fonte do sinal (Projeto, Ponto, Companion). */
    source: string;
    sourceTone?: "neutral" | "brand" | "success" | "warning" | "info";
    time: string;
    /** Destino clicável do cartão (a Tarefa ou o Projeto da Atividade). */
    href?: string | null;
    /** Rótulo curto do destino (ex.: "Abrir Tarefa", "Abrir Projeto"). */
    hrefLabel?: string;
    class?: string;
  };

  let {
    actor,
    action,
    target,
    source,
    sourceTone = "neutral",
    time,
    href = null,
    hrefLabel = "Abrir",
    class: className = ""
  }: ActivityCardProps = $props();
</script>

{#if href}
  <article class="activity-card clickable {className}">
    <a class="card-link" {href} aria-label={`${hrefLabel}: ${target}`}>
      <span class="sr-only">{hrefLabel}: </span>
    </a>
    <Avatar name={actor} size="sm" />
    <div class="body">
      <p class="line">
        <strong>{actor}</strong>
        {action}
        <span class="target">{target}</span>
      </p>
      <div class="meta">
        <Chip tone={sourceTone}>{source}</Chip>
        <span class="time">{time}</span>
      </div>
    </div>
    <span class="open" aria-hidden="true">{hrefLabel}</span>
  </article>
{:else}
  <article class="activity-card {className}">
    <Avatar name={actor} size="sm" />
    <div class="body">
      <p class="line">
        <strong>{actor}</strong>
        {action}
        <span class="target">{target}</span>
      </p>
      <div class="meta">
        <Chip tone={sourceTone}>{source}</Chip>
        <span class="time">{time}</span>
      </div>
    </div>
  </article>
{/if}

<style>
  .activity-card {
    position: relative;
    display: flex;
    gap: 0.7rem;
    align-items: flex-start;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.75rem 0.85rem;
    background: var(--card);
    color: var(--card-foreground);
    transition:
      border-color 0.15s,
      background 0.15s;
  }

  .activity-card.clickable:hover {
    border-color: var(--border-strong);
    background: var(--surface-card-raised);
  }

  /* O cartão inteiro é clicável: o link estende a área para cobrir o cartão. */
  .card-link {
    position: absolute;
    z-index: 1;
    inset: 0;
    border-radius: inherit;
    text-decoration: none;
  }

  .card-link:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .body {
    min-width: 0;
    flex: 1 1 auto;
  }

  .line {
    margin: 0;
    color: var(--text-body);
    font-size: 0.8rem;
    line-height: 1.45;
  }

  .line strong {
    color: var(--text-strong);
    font-weight: 700;
  }

  .target {
    color: var(--brand-strong);
    font-weight: 600;
  }

  .meta {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-top: 0.4rem;
  }

  .meta .time::before {
    content: "·";
    margin-right: 0.5rem;
    color: var(--text-subtle);
  }

  .time {
    color: var(--text-subtle);
    font-size: 0.68rem;
  }

  /* Pista discreta dentro do cartão; vira acento no hover. */
  .open {
    flex: 0 0 auto;
    align-self: center;
    color: var(--text-subtle);
    font: 700 0.68rem var(--app-font-display);
    white-space: nowrap;
    transition: color 0.15s;
  }

  .activity-card.clickable:hover .open {
    color: var(--brand-strong);
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }
</style>
