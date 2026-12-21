<script lang="ts">
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import PresenceDot from "#lib/components/social/PresenceDot/PresenceDot.svelte";
  import SeguirConexao from "#lib/components/social/SeguirConexao/SeguirConexao.svelte";
  import type { ProjetoResumo } from "#lib/projeto.ts";
  import type { VinculoMembro } from "#lib/conexoes.ts";

  type TimePulsoProps = {
    projeto: ProjetoResumo;
    /** Estado de vínculo por Membro do Projeto (chave: userId), vindo do layout. */
    vinculos: Record<string, VinculoMembro>;
    /** Usuário atual: não há botão de seguir a si mesmo. */
    currentUserId: string | null;
  };

  let { projeto, vinculos, currentUserId }: TimePulsoProps = $props();
  // Estado de vínculo (seguindo / me segue / colega) de cada Membro do Projeto.
  function seguindo(userId: string): boolean {
    return vinculos[userId]?.seguindo === true;
  }
</script>

<aside class="time-pulso" aria-label="Time do projeto e pulso">
  <header class="panel-header">
    <span class="kicker">Projeto</span>
    <h2>Time do projeto</h2>
  </header>

  {#if projeto.members.length > 0}
    <ul class="members">
      {#each projeto.members as member (member.id)}
        <li>
          <Avatar name={member.label} size="sm" />
          <span class="member-name">{member.label}</span>
          <Chip tone={member.role === "viewer" ? "neutral" : "brand"}>
            {member.role === "viewer"
              ? "Cliente"
              : member.role === "owner" || member.role === "admin"
                ? "Gerente"
                : "Desenvolvedor"}
          </Chip>
          {#if member.userId && member.userId !== currentUserId}
            <SeguirConexao
              usuarioId={member.userId}
              seguindo={seguindo(member.userId)}
              nome={member.label}
              size="sm"
            />
          {/if}
        </li>
      {/each}
    </ul>
  {:else}
    <p class="empty">Nenhum Membro do Projeto ainda.</p>
  {/if}

  <section class="pulse" aria-label="Pulso do Projeto">
    <h3>Pulso</h3>
    <dl>
      <div>
        <dt>Progresso</dt>
        <dd>{projeto.progress}%</dd>
      </div>
      <div>
        <dt>Entregas</dt>
        <dd>{projeto.doneCount} de {projeto.taskCount} Tarefas</dd>
      </div>
      <div>
        <dt>Membros</dt>
        <dd>{projeto.members.length}</dd>
      </div>
    </dl>
    <div class="pulse-track" aria-hidden="true">
      <i style={`width: ${projeto.progress}%`}></i>
    </div>
    <div class="presence-neutral">
      <PresenceDot state="offline" label="Presença de terceiros em breve" />
      <span>Atividade ao vivo do time em breve</span>
    </div>
  </section>
</aside>

<style>
  .time-pulso {
    display: grid;
    align-content: start;
    gap: 1rem;
  }

  .kicker {
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  h2 {
    margin: 0.2rem 0 0;
    color: var(--text-strong);
    font: 800 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .members {
    display: grid;
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .members li {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    min-width: 0;
  }

  .member-name {
    flex: 1 1 auto;
    min-width: 0;
    overflow: hidden;
    color: var(--text-body);
    font-size: 0.78rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .pulse {
    display: grid;
    gap: 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.75rem;
    background: var(--surface-soft);
  }

  h3 {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  dl {
    display: grid;
    gap: 0.4rem;
    margin: 0;
  }

  dl div {
    display: flex;
    justify-content: space-between;
    gap: 0.5rem;
    font-size: 0.74rem;
  }

  dt {
    color: var(--text-muted);
  }

  dd {
    margin: 0;
    color: var(--text-strong);
    font-weight: 700;
  }

  .pulse-track {
    height: 0.36rem;
    overflow: hidden;
    border-radius: 1rem;
    background: var(--project-progress-track);
  }

  .pulse-track i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--project-progress-bar);
  }

  .presence-neutral {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-subtle);
    font-size: 0.7rem;
  }

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.72rem;
  }
</style>
