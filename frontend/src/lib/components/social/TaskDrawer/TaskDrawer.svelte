<script lang="ts">
  import { enhance } from "$app/forms";
  import { tick } from "svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import type { HomePriority } from "#lib/boards.ts";
  import type { ProjetoResumo } from "#lib/projeto.ts";
  import { formatDuration } from "#lib/atividade.ts";
  import {
    companionTimeForTask,
    type AuditLog,
    type BoardCompanionTime,
    type CompanionTaskTime
  } from "#lib/metricas.ts";

  export type DrawerTask = {
    id: string;
    title: string;
    description: string | null;
    columnId: string;
    columnName: string;
    assigneeId: string | null;
    priority: HomePriority;
    dueDate: string | null;
  };

  type TaskDrawerProps = {
    task: DrawerTask | null;
    projeto: ProjetoResumo;
    members: { userId: string; label: string }[];
    columns: { id: string; name: string }[];
    priorityOptions: { value: HomePriority; label: string }[];
    priorityLabels: Record<HomePriority, string>;
    audit: AuditLog[];
    loadingAudit: boolean;
    companionTime: BoardCompanionTime | null;
    canEdit: boolean;
    onClose: () => void;
  };

  let {
    task,
    projeto,
    members,
    columns,
    priorityOptions,
    priorityLabels,
    audit,
    loadingAudit,
    companionTime,
    canEdit,
    onClose
  }: TaskDrawerProps = $props();

  let editing = $state(false);
  let editTitle = $state("");
  let editDescription = $state("");
  let editPriority = $state<HomePriority>("medium");
  let editAssignee = $state("");
  let editColumn = $state("");
  let editDue = $state("");
  let moveForm = $state<HTMLFormElement | null>(null);
  let moveTaskId = $state("");
  let moveColumnId = $state("");
  let saving = $state(false);

  let taskTime = $derived(task ? companionTimeForTask(companionTime, task.id) : null);

  // Ao trocar de Tarefa, volta para o modo leitura e reabre o formulário do zero.
  $effect(() => {
    if (task) {
      editing = false;
      editTitle = task.title;
      editDescription = task.description ?? "";
      editPriority = task.priority;
      editAssignee = task.assigneeId ?? "";
      editColumn = task.columnId;
      editDue = task.dueDate ? task.dueDate.slice(0, 10) : "";
    }
  });

  function startEdit() {
    if (!task) return;
    editTitle = task.title;
    editDescription = task.description ?? "";
    editPriority = task.priority;
    editAssignee = task.assigneeId ?? "";
    editColumn = task.columnId;
    editDue = task.dueDate ? task.dueDate.slice(0, 10) : "";
    editing = true;
  }

  async function move(event: Event) {
    const select = event.currentTarget as HTMLSelectElement;
    if (!task || !select.value || select.value === task.columnId) return;
    moveTaskId = task.id;
    moveColumnId = select.value;
    await tick();
    moveForm?.requestSubmit();
  }

  function formatDueDate(value: string | null) {
    if (!value) return null;
    const parsed = new Date(`${value}T00:00:00`);
    return Number.isNaN(parsed.getTime())
      ? null
      : parsed.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "2-digit" });
  }

  function formatWhen(value: string) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? ""
      : parsed.toLocaleString("pt-BR", {
          day: "2-digit",
          month: "2-digit",
          hour: "2-digit",
          minute: "2-digit"
        });
  }

  function memberLabel(member: { label: string }) {
    return member.label;
  }

  function companionLabel(time: CompanionTaskTime | null) {
    if (!time) return null;
    return time.sessionsCount === 1
      ? `${formatDuration(time.durationSeconds)} · 1 sessão`
      : `${formatDuration(time.durationSeconds)} · ${time.sessionsCount} sessões`;
  }
</script>

{#if task}
  <button
    class="drawer-backdrop"
    type="button"
    aria-label="Fechar detalhe da Tarefa"
    onclick={onClose}
  ></button>
  <div class="task-drawer" role="dialog" aria-modal="true" aria-labelledby="task-drawer-title">
    <header class="drawer-head">
      <div class="drawer-kicker">
        <span>Projeto</span>
        <span aria-hidden="true">/</span>
        <span>Tarefa</span>
      </div>
      <button type="button" class="close" aria-label="Fechar detalhe da Tarefa" onclick={onClose}>
        Fechar
      </button>
    </header>

    <div class="drawer-body">
      {#if editing && canEdit}
        <form
          method="POST"
          action="?/update"
          use:enhance={() => {
            saving = true;
            return async ({ update }) => {
              await update();
              saving = false;
              editing = false;
            };
          }}
          class="edit-form"
        >
          <input type="hidden" name="task_id" value={task.id} />
          <label class="field">
            <span>Título <b>*</b></span>
            <input name="title" bind:value={editTitle} maxlength="255" required />
          </label>
          <label class="field">
            <span>Descrição</span>
            <textarea name="description" bind:value={editDescription} rows="4"></textarea>
          </label>
          <div class="field-grid">
            <label class="field">
              <span>Prioridade</span>
              <select name="priority" bind:value={editPriority}>
                {#each priorityOptions as option (option.value)}
                  <option value={option.value}>{option.label}</option>
                {/each}
              </select>
            </label>
            <label class="field">
              <span>Coluna</span>
              <select name="column_id" bind:value={editColumn}>
                {#each columns as column (column.id)}
                  <option value={column.id}>{column.name}</option>
                {/each}
              </select>
            </label>
            <label class="field">
              <span>Responsável</span>
              <select name="assignee_id" bind:value={editAssignee}>
                <option value="">Sem responsável</option>
                {#each members as member (member.userId)}
                  <option value={member.userId}>{memberLabel(member)}</option>
                {/each}
              </select>
            </label>
            <label class="field">
              <span>Prazo</span>
              <input name="due_date" type="date" bind:value={editDue} />
            </label>
          </div>
          <footer class="edit-actions">
            <button class="ghost" type="button" onclick={() => (editing = false)}>Cancelar</button>
            <button class="primary" type="submit" disabled={saving}>
              {saving ? "Salvando…" : "Salvar Tarefa"}
            </button>
          </footer>
        </form>
      {:else}
        <div class="drawer-title-row">
          <h2 id="task-drawer-title">{task.title}</h2>
          {#if canEdit}
            <button type="button" class="ghost small" onclick={startEdit}>Editar</button>
          {/if}
        </div>

        <div class="badges">
          <Chip tone={task.priority === "urgent" ? "danger" : task.priority === "high" ? "warning" : "neutral"}>
            Prioridade: {priorityLabels[task.priority]}
          </Chip>
          <Chip tone="brand">{task.columnName}</Chip>
          <Chip tone="neutral">
            {task.assigneeId
              ? `Responsável: ${members.find((m) => m.userId === task.assigneeId)?.label ?? "Membro do Projeto"}`
              : "Sem responsável"}
          </Chip>
          {#if formatDueDate(task.dueDate)}
            <Chip tone="neutral">Prazo: {formatDueDate(task.dueDate)}</Chip>
          {/if}
        </div>

        {#if task.description}
          <p class="task-description">{task.description}</p>
        {:else}
          <p class="task-description muted">Sem descrição.</p>
        {/if}

        {#if canEdit}
          <div class="quick-actions">
            <label class="inline-select">
              <span>Mover para</span>
              <select
                aria-label={`Mover ${task.title} para outra coluna`}
                value={task.columnId}
                onchange={move}
              >
                {#each columns as column (column.id)}
                  <option value={column.id}>{column.name}</option>
                {/each}
              </select>
            </label>
            <form
              method="POST"
              action="?/assign"
              use:enhance
              class="inline-select"
            >
              <input type="hidden" name="task_id" value={task.id} />
              <label class="inline-select">
                <span>Responsável</span>
                <select
                  name="assignee_id"
                  aria-label={`Responsável por ${task.title}`}
                  value={task.assigneeId ?? ""}
                  onchange={(event) => (event.currentTarget as HTMLSelectElement).form?.requestSubmit()}
                >
                  <option value="">Sem responsável</option>
                  {#each members as member (member.userId)}
                    <option value={member.userId}>{memberLabel(member)}</option>
                  {/each}
                </select>
              </label>
            </form>
          </div>

          <form method="POST" action="?/delete" use:enhance class="danger-zone">
            <input type="hidden" name="task_id" value={task.id} />
            <button type="submit" class="danger">Excluir Tarefa</button>
          </form>
        {/if}
      {/if}

      <section class="drawer-section" aria-labelledby="task-time-heading">
        <h3 id="task-time-heading">Tempo do Companion nesta Tarefa</h3>
        {#if taskTime}
          <p class="time-value">{companionLabel(taskTime)}</p>
        {:else}
          <p class="muted">O Companion ainda não registrou sessões nesta Tarefa.</p>
        {/if}
        <p class="source-note">
          Fonte: <strong>Companion</strong> (sessões por Tarefa). O Ponto é registrado por Projeto
          e nunca é somado a este tempo.
        </p>
      </section>

      <section class="drawer-section" aria-labelledby="task-audit-heading">
        <h3 id="task-audit-heading">Histórico de auditoria</h3>
        {#if loadingAudit}
          <p class="muted">Carregando histórico…</p>
        {:else if audit.length === 0}
          <p class="muted">Nenhuma alteração registrada para esta Tarefa.</p>
        {:else}
          <ol class="audit-list">
            {#each audit as log (log.id)}
              <li>
                <span class="audit-action">{log.actionLabel}</span>
                <span class="audit-when">{formatWhen(log.createdAt)}</span>
                {#if log.changes}
                  <span class="audit-detail">{log.changes}</span>
                {/if}
              </li>
            {/each}
          </ol>
        {/if}
      </section>
    </div>

    <form
      method="POST"
      action="?/move"
      use:enhance
      bind:this={moveForm}
      class="hidden-form"
      aria-hidden="true"
      tabindex="-1"
    >
      <input type="hidden" name="task_id" value={moveTaskId} />
      <input type="hidden" name="column_id" value={moveColumnId} />
    </form>
  </div>
{/if}

<style>
  .drawer-backdrop {
    position: fixed;
    z-index: 40;
    inset: 0;
    border: 0;
    background: var(--scrim-bg);
    backdrop-filter: blur(4px);
    cursor: default;
  }

  .task-drawer {
    position: fixed;
    z-index: 41;
    top: 0;
    right: 0;
    bottom: 0;
    width: min(30rem, 100vw);
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    border-left: 1px solid var(--modal-border);
    background: var(--modal-bg);
    color: var(--foreground);
    box-shadow: var(--modal-shadow);
  }

  .drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    padding: 1.1rem 1.2rem 0.8rem;
    border-bottom: 1px solid var(--border-default);
  }

  .drawer-kicker {
    display: inline-flex;
    gap: 0.35rem;
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .close {
    min-height: 2.25rem;
    border: 1px solid var(--border);
    border-radius: var(--app-radius-sm);
    padding: 0.3rem 0.7rem;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    font: 700 0.7rem var(--app-font-display);
    line-height: 1;
  }

  .close:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .drawer-body {
    display: grid;
    align-content: start;
    gap: 0.9rem;
    padding: 1rem 1.2rem 1.5rem;
    overflow-y: auto;
  }

  .drawer-title-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.6rem;
  }

  h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.15rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .badges {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .task-description {
    margin: 0;
    color: var(--text-body);
    font-size: 0.84rem;
    line-height: 1.55;
    white-space: pre-wrap;
  }

  .muted {
    color: var(--text-muted);
    font-size: 0.78rem;
  }

  .quick-actions {
    display: grid;
    gap: 0.55rem;
    padding: 0.75rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
  }

  .inline-select {
    display: grid;
    gap: 0.25rem;
    color: var(--text-subtle);
    font-size: 0.7rem;
    font-weight: 700;
  }

  select,
  input,
  textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--kanban-field-border);
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 0.6rem;
    background: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
    font: 600 0.76rem var(--app-font-display);
  }

  textarea {
    resize: vertical;
    font-weight: 500;
  }

  .danger-zone {
    display: flex;
    justify-content: flex-start;
  }

  .danger {
    border: 1px solid var(--alert-danger-border);
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 0.75rem;
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
    font: 700 0.74rem var(--app-font-display);
    cursor: pointer;
  }

  .drawer-section {
    display: grid;
    gap: 0.4rem;
    border-top: 1px solid var(--border-default);
    padding-top: 0.85rem;
  }

  h3 {
    margin: 0;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .time-value {
    margin: 0;
    color: var(--text-strong);
    font: 800 1rem var(--app-font-display);
  }

  .source-note {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.72rem;
    line-height: 1.5;
  }

  .source-note strong {
    color: var(--text-body);
  }

  .audit-list {
    display: grid;
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .audit-list li {
    display: grid;
    gap: 0.1rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.6rem;
    background: var(--surface-soft);
  }

  .audit-action {
    color: var(--text-strong);
    font: 700 0.76rem var(--app-font-display);
  }

  .audit-when,
  .audit-detail {
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .audit-detail {
    word-break: break-word;
  }

  .edit-form {
    display: grid;
    gap: 0.6rem;
  }

  .field {
    display: grid;
    gap: 0.3rem;
    color: var(--kanban-field-label);
    font-size: 0.74rem;
    font-weight: 700;
  }

  .field b {
    color: var(--state-danger);
  }

  .field-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.55rem;
  }

  .edit-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
  }

  .primary,
  .ghost {
    min-height: 2.5rem;
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.85rem;
    cursor: pointer;
    font: 700 0.78rem var(--app-font-display);
  }

  .primary {
    border: 0;
    background: var(--brand);
    color: var(--brand-fg);
  }

  .ghost {
    border: 1px solid var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .ghost.small {
    min-height: 2rem;
    padding: 0.35rem 0.65rem;
    font-size: 0.72rem;
  }

  .primary:focus-visible,
  .ghost:focus-visible,
  .close:focus-visible,
  .danger:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .hidden-form {
    display: none;
  }

  @media (max-width: 900px) {
    .task-drawer {
      top: auto;
      left: 0;
      width: 100vw;
      max-height: 88dvh;
      border-left: 0;
      border-top: 1px solid var(--modal-border);
      border-radius: var(--app-radius-xl) var(--app-radius-xl) 0 0;
    }
  }
</style>
