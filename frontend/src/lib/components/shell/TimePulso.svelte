<script lang="ts">
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import ProfileHoverCard from "#lib/components/social/ProfileHoverCard/ProfileHoverCard.svelte";
  import SeguirConexao from "#lib/components/social/SeguirConexao/SeguirConexao.svelte";
  import type { ProjetoResumo, ProjectMember } from "#lib/projeto.ts";
  import type { VinculoMembro } from "#lib/conexoes.ts";
  import { presencaPublicToDotState, type PresencaAtivo } from "#lib/presenca.ts";

  type TimePulsoProps = {
    projeto: ProjetoResumo;
    /** Estado de vínculo por Membro do Projeto (chave: userId), vindo do layout. */
    vinculos: Record<string, VinculoMembro>;
    /** Usuário atual: não há botão de seguir a si mesmo. */
    currentUserId: string | null;
    /** Presença ao vivo indexada por userId (`GET /api/v1/presenca/ativos`). */
    presencas?: Record<string, PresencaAtivo>;
  };

  let { projeto, vinculos, currentUserId, presencas }: TimePulsoProps = $props();

  type GrupoPapel = {
    key: string;
    label: string;
    members: ProjectMember[];
  };

  let grupos = $derived.by<GrupoPapel[]>(() => {
    const gerentes = projeto.members.filter(
      (m) => m.role === "owner" || m.role === "admin"
    );
    const devs = projeto.members.filter((m) => m.role === "member");
    const clientes = projeto.members.filter((m) => m.role === "viewer");

    return [
      { key: "gerente", label: "Gerentes", members: gerentes },
      { key: "dev", label: "Desenvolvedores", members: devs },
      { key: "cliente", label: "Clientes", members: clientes }
    ].filter((g) => g.members.length > 0);
  });

  function seguindo(userId: string): boolean {
    return vinculos[userId]?.seguindo === true;
  }

  function dotStateFor(userId: string): "online" | "focused" | "offline" {
    const item = presencas?.[userId];
    if (!item || !item.ativo) return "offline";
    const mapped = presencaPublicToDotState(item.estado);
    return mapped === "invisible" ? "offline" : mapped;
  }

  function activityFor(userId: string): string | null {
    const item = presencas?.[userId];
    if (!item || !item.ativo) return null;
    return item.atividade ?? (item.estado === "focado" ? "Focado agora" : "Online agora");
  }

  let ativosNoProjeto = $derived.by(() => {
    if (!presencas) return null;
    let count = 0;
    for (const member of projeto.members) {
      if (member.userId && presencas[member.userId]?.ativo) count += 1;
    }
    return count;
  });
</script>

<aside class="time-pulso" aria-label="Time do projeto e pulso">
  <header class="panel-header">
    <div class="title-row">
      <Icon name="users" size={16} class="title-icon" />
      <h2>Time do projeto</h2>
    </div>
    <p class="subtitle tabular-nums">
      {projeto.members.length}
      {projeto.members.length === 1 ? "participante" : "participantes"}
    </p>
  </header>

  {#if grupos.length > 0}
    <div class="role-groups">
      {#each grupos as grupo (grupo.key)}
        <section class="role-group" aria-label={grupo.label}>
          <h3 class="group-heading">
            <span>{grupo.label}</span>
            <span class="group-count tabular-nums">{grupo.members.length}</span>
          </h3>
          <ul class="members">
            {#each grupo.members as member (member.id)}
              {@const dotState = dotStateFor(member.userId)}
              {@const activity = activityFor(member.userId)}
              <li class="member-card">
                <ProfileHoverCard usuarioId={member.userId ?? ""} nome={member.label}>
                  <a class="member-link" href={`/pessoas/${member.userId}`}>
                    <Avatar
                      name={member.label}
                      size="sm"
                      presence={dotState}
                      decorative
                    />
                    <div class="member-body">
                      <span class="member-name">{member.label}</span>
                      {#if activity}
                        <span class="member-activity">{activity}</span>
                      {/if}
                    </div>
                  </a>
                </ProfileHoverCard>
                {#if member.userId && member.userId !== currentUserId}
                  <div class="member-action">
                    <SeguirConexao
                      usuarioId={member.userId}
                      seguindo={seguindo(member.userId)}
                      nome={member.label}
                      size="sm"
                    />
                  </div>
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/each}
    </div>
  {:else}
    <p class="empty">Nenhum Membro do Projeto ainda.</p>
  {/if}

  <section class="pulse" aria-label="Pulso do Projeto">
    <h3 class="pulse-title">
      <Icon name="chart" size={14} class="pulse-icon" />
      <span>Pulso</span>
    </h3>
    <dl>
      <div>
        <dt>Progresso</dt>
        <dd class="tabular-nums">{projeto.progress}%</dd>
      </div>
      <div>
        <dt>Entregas</dt>
        <dd class="tabular-nums">{projeto.doneCount} / {projeto.taskCount}</dd>
      </div>
      <div>
        <dt>Membros</dt>
        <dd class="tabular-nums">{projeto.members.length}</dd>
      </div>
      {#if ativosNoProjeto !== null}
        <div>
          <dt>Ativos agora</dt>
          <dd class="tabular-nums" class:live={ativosNoProjeto > 0}>
            {ativosNoProjeto}
          </dd>
        </div>
      {/if}
    </dl>
    <div
      class="pulse-track"
      role="progressbar"
      aria-label="Progresso do Projeto"
      aria-valuenow={projeto.progress}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <i style={`width: ${projeto.progress}%`}></i>
    </div>
  </section>
</aside>

<style>
  .time-pulso {
    display: grid;
    align-content: start;
    gap: 1.15rem;
  }

  .panel-header {
    display: grid;
    gap: 0.2rem;
  }

  .title-row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
  }

  .title-row :global(.title-icon) {
    color: var(--social-accent);
    flex: 0 0 auto;
  }

  h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 0.96rem var(--app-font-display);
    letter-spacing: -0.015em;
  }

  .subtitle {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .role-groups {
    display: grid;
    gap: 1rem;
  }

  .role-group {
    display: grid;
    gap: 0.45rem;
  }

  .group-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin: 0;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
  }

  .group-count {
    color: var(--text-subtle);
  }

  .members {
    display: grid;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .member-card {
    display: grid;
    gap: 0.45rem;
    padding: 0.5rem 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-card);
    transition:
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .member-card:hover {
    border-color: var(--border-strong);
    background: var(--surface-hover);
  }

  .member-link {
    display: flex;
    align-items: flex-start;
    gap: 0.6rem;
    min-width: 0;
    text-decoration: none;
    color: inherit;
    border-radius: var(--app-radius-sm);
  }

  .member-link:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  .member-body {
    display: grid;
    gap: 0.12rem;
    min-width: 0;
    flex: 1 1 auto;
  }

  .member-name {
    color: var(--text-strong);
    font: 600 var(--text-size-sm) var(--app-font-body);
    line-height: 1.3;
    overflow-wrap: anywhere;
  }

  .member-activity {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .member-action {
    display: flex;
    justify-content: flex-end;
  }

  .pulse {
    display: grid;
    gap: 0.6rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.8rem;
    background: var(--surface-soft);
  }

  .pulse-title {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-xs) var(--app-font-display);
  }

  .pulse-title :global(.pulse-icon) {
    color: var(--brand);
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
    font-size: var(--text-size-xs);
  }

  dt {
    color: var(--text-muted);
  }

  dd {
    margin: 0;
    color: var(--text-strong);
    font-weight: 700;
  }

  dd.live {
    color: var(--state-success);
  }

  .pulse-track {
    height: 0.38rem;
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

  .empty {
    margin: 0;
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  @media (prefers-reduced-motion: reduce) {
    .member-card {
      transition: none;
    }
  }
</style>
