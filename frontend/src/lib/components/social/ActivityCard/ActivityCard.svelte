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
    class?: string;
  };

  let {
    actor,
    action,
    target,
    source,
    sourceTone = "neutral",
    time,
    class: className = ""
  }: ActivityCardProps = $props();
</script>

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

<style>
  .activity-card {
    display: flex;
    gap: 0.7rem;
    align-items: flex-start;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.75rem 0.85rem;
    background: var(--card);
    color: var(--card-foreground);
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

  .time {
    color: var(--text-subtle);
    font-size: 0.68rem;
  }
</style>
