<script lang="ts">
  import { enhance } from "$app/forms";
  import { tick } from "svelte";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import Chip from "#lib/components/social/Chip/Chip.svelte";
  import ConfirmDialog from "#lib/components/social/ConfirmDialog/ConfirmDialog.svelte";
  import type { HomePriority } from "#lib/boards.ts";
  import type { ProjetoResumo } from "#lib/projeto.ts";
  import { formatDate, formatDateTime, formatDuration } from "#lib/formatters.ts";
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
  let deleteForm = $state<HTMLFormElement | null>(null);
  let moveTaskId = $state("");
  let moveColumnId = $state("");
  let saving = $state(false);
  let deleting = $state(false);
  let confirmDeleteOpen = $state(false);

  let taskTime = $derived(task ? companionTimeForTask(companionTime, task.id) : null);
  let assignee = $derived(
    task?.assigneeId ? members.find((m) => m.userId === task.assigneeId) ?? null : null
  );
  let formattedDueDate = $derived(
    task?.dueDate ? formatDate(task.dueDate.length === 10 ? `${task.dueDate}T00:00:00` : task.dueDate) : null
  );

  // Ao trocar de Tarefa, volta para o modo leitura e reabre o formulário do zero.
  $effect(() => {
    if (task) {
      editing = false;
      confirmDeleteOpen = false;
      deleting = false;
      saving = false;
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

  function handleKeydown(event: KeyboardEvent) {
    if (!task || event.key !== "Escape") return;
    // Se o ConfirmDialog estiver aberto, deixa o <dialog> nativo tratar o Esc.
    if (confirmDeleteOpen) return;
    event.preventDefault();
    onClose();
  }

  function requestDeleteConfirm() {
    confirmDeleteOpen = true;
  }

  async function confirmDelete() {
    if (!deleteForm) return;
    deleting = true;
    await tick();
    deleteForm.requestSubmit();
  }

  function companionLabel(time: CompanionTaskTime | null) {
    if (!time) return null;
    return time.sessionsCount === 1
      ? `${formatDuration(time.durationSeconds)} · 1 sessão`
      : `${formatDuration(time.durationSeconds)} · ${time.sessionsCount} sessões`;
  }
</script>

<svelte:window onkeydown={handleKeydown} />

{#if task}
  <button
    class="drawer-backdrop"
    type="button"
    aria-label="Fechar detalhe da Tarefa"
    onclick={onClose}
  ></button>
  <div
    class="task-drawer"
    role="dialog"
    aria-modal="true"
    aria-labelledby="task-drawer-title"
  >
    <header class="drawer-head">
      <div class="drawer-breadcrumb">
        <span>{projeto.title}</span>
        <Icon name="chevron-right" size={14} />
        <span>Tarefa</span>
      </div>
      <button
        type="button"
        class="close"
        aria-label="Fechar detalhe da Tarefa"
        onclick={onClose}
      >
        <Icon name="x" size={16} />
        <span>Fechar</span>
      </button>
    </header>

    <div class="drawer-body">
      {#if editing && canEdit}
        <h2 id="task-drawer-title" class="edit-heading">Editar Tarefa</h2>
        <form
          method="POST"
          action="?/update"
          autocomplete="off"
          use:enhance={() => {
            saving = true;
            return async ({ result, update }) => {
              await update();
              saving = false;
              if (result.type === "success") {
                editing = false;
              }
            };
          }}
          class="edit-form"
        >
          <input type="hidden" name="task_id" value={task.id} />
          <label class="field">
            <span>Título <b aria-hidden="true">*</b></span>
            <input name="title" bind:value={editTitle} maxlength="255" required autocomplete="off" />
          </label>
          <label class="field">
            <span>Descrição</span>
            <textarea
              name="description"
              bind:value={editDescription}
              rows="4"
              placeholder="Adicione contexto para a equipe…"
              autocomplete="off"
            ></textarea>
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
                  <option value={member.userId}>{member.label}</option>
                {/each}
              </select>
            </label>
            <label class="field">
              <span>Prazo</span>
              <input name="due_date" type="date" bind:value={editDue} autocomplete="off" />
            </label>
          </div>
          <footer class="edit-actions">
            <button class="ghost" type="button" disabled={saving} onclick={() => (editing = false)}>
              Cancelar
            </button>
            <button class="primary" type="submit" disabled={saving} aria-busy={saving}>
              {saving ? "Salvando…" : "Salvar alterações"}
            </button>
          </footer>
        </form>
      {:else}
        <div class="drawer-title-row">
          <h2 id="task-drawer-title">{task.title}</h2>
          {#if canEdit}
            <button type="button" class="ghost small" onclick={startEdit}>
              <Icon name="edit" size={14} />
              <span>Editar</span>
            </button>
          {/if}
        </div>

        <div class="chips-row">
          <Chip
            tone={task.priority === "urgent"
              ? "danger"
              : task.priority === "high"
                ? "warning"
                : task.priority === "low"
                  ? "info"
                  : "neutral"}
          >
            <Icon name="flag" size={13} />
            <span>{priorityLabels[task.priority]}</span>
          </Chip>
          <Chip tone="brand">{task.columnName}</Chip>
          {#if formattedDueDate && formattedDueDate !== "—"}
            <Chip tone="neutral">
              <Icon name="calendar" size={13} />
              <span class="tabular-nums">{formattedDueDate}</span>
            </Chip>
          {/if}
        </div>

        <div class="assignee-row">
          <span class="meta-label">Responsável</span>
          {#if assignee}
            <a class="assignee-link" href={`/pessoas/${encodeURIComponent(assignee.userId)}`}>
              <Avatar name={assignee.label} size="xs" decorative />
              <span>{assignee.label}</span>
            </a>
          {:else if task.assigneeId}
            <a class="assignee-link" href={`/pessoas/${encodeURIComponent(task.assigneeId)}`}>
              <Avatar name="Membro" size="xs" decorative />
              <span>Membro do Projeto</span>
            </a>
          {:else}
            <span class="muted">Sem responsável</span>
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
            <form method="POST" action="?/assign" use:enhance class="inline-select">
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
                    <option value={member.userId}>{member.label}</option>
                  {/each}
                </select>
              </label>
            </form>
          </div>

          <div class="danger-zone">
            <button
              type="button"
              class="danger"
              disabled={deleting}
              onclick={requestDeleteConfirm}
            >
              <Icon name="trash" size={14} />
              <span>Excluir Tarefa</span>
            </button>
          </div>
        {/if}
      {/if}

      <section class="drawer-section companion-block" aria-labelledby="task-time-heading">
        <div class="section-heading">
          <Icon name="laptop" size={16} />
          <h3 id="task-time-heading">Tempo do Companion</h3>
        </div>
        {#if taskTime}
          <p class="time-value tabular-nums">{companionLabel(taskTime)}</p>
        {:else}
          <p class="muted">Nenhuma sessão registrada nesta Tarefa.</p>
        {/if}
      </section>

      <section class="drawer-section" aria-labelledby="task-audit-heading">
        <div class="section-heading">
          <Icon name="clock" size={16} />
          <h3 id="task-audit-heading">Histórico de alterações</h3>
        </div>
        {#if loadingAudit}
          <p class="muted">Carregando histórico…</p>
        {:else if audit.length === 0}
          <p class="muted">Nenhuma alteração registrada para esta Tarefa.</p>
        {:else}
          <ol class="audit-list">
            {#each audit as log (log.id)}
              <li>
                <div class="audit-top">
                  <span class="audit-action">{log.actionLabel}</span>
                  <span class="audit-when tabular-nums">{formatDateTime(log.createdAt)}</span>
                </div>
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

    <form
      method="POST"
      action="?/delete"
      use:enhance={() => {
        deleting = true;
        return async ({ result, update }) => {
          await update();
          deleting = false;
          confirmDeleteOpen = false;
          if (result.type === "success") {
            onClose();
          }
        };
      }}
      bind:this={deleteForm}
      class="hidden-form"
      aria-hidden="true"
      tabindex="-1"
    >
      <input type="hidden" name="task_id" value={task.id} />
    </form>
  </div>

  <ConfirmDialog
    bind:open={confirmDeleteOpen}
    title="Excluir Tarefa?"
    description={`“${task.title}” será removida do Quadro. Essa ação não pode ser desfeita.`}
    confirmLabel="Excluir Tarefa"
    cancelLabel="Cancelar"
    variant="destructive"
    busy={deleting}
    onConfirm={confirmDelete}
  />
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
    width: min(31rem, 100vw);
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    border-left: 1px solid var(--modal-border);
    background: var(--modal-bg);
    color: var(--foreground);
    box-shadow: var(--modal-shadow);
    overscroll-behavior: contain;
  }

  .drawer-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 1rem 1.25rem;
    border-bottom: 1px solid var(--divider-hairline);
    flex: 0 0 auto;
  }

  .drawer-breadcrumb {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    min-width: 0;
    color: var(--text-subtle);
    font: 500 var(--text-size-xs) var(--app-font-body);
  }

  .drawer-breadcrumb span {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .close {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    min-height: 2.15rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    padding: 0.3rem 0.65rem;
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    font: 600 var(--text-size-xs) var(--app-font-display);
    flex: 0 0 auto;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .close:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .drawer-body {
    display: grid;
    align-content: start;
    gap: 1rem;
    padding: 1.15rem 1.25rem 1.5rem;
    overflow-y: auto;
    overscroll-behavior: contain;
    flex: 1 1 auto;
  }

  .drawer-title-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
  }

  h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 var(--text-size-xl)/1.3 var(--app-font-display);
    letter-spacing: -0.02em;
    text-wrap: balance;
    min-width: 0;
    word-break: break-word;
  }

  .edit-heading {
    margin-bottom: -0.25rem;
  }

  .chips-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .assignee-row {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    font-size: var(--text-size-sm);
  }

  .meta-label {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .assignee-link {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-strong);
    font-weight: 600;
    text-decoration: none;
    border-radius: var(--app-radius-sm);
    padding: 0.15rem 0.4rem 0.15rem 0.15rem;
    transition: background-color 140ms ease;
  }

  .assignee-link:hover {
    background: var(--surface-hover);
    text-decoration: underline;
  }

  .assignee-link:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .task-description {
    margin: 0;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    line-height: 1.6;
    white-space: pre-wrap;
    word-break: break-word;
  }

  .muted {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  .quick-actions {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.75rem;
    padding: 0.85rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
  }

  .inline-select {
    display: grid;
    gap: 0.3rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    font-weight: 600;
    min-width: 0;
  }

  select,
  input,
  textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--kanban-field-border);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.65rem;
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
    font: 500 var(--text-size-sm) var(--app-font-body);
  }

  select option {
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
  }

  select:focus-visible,
  input:focus-visible,
  textarea:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  textarea {
    resize: vertical;
  }

  .danger-zone {
    display: flex;
    justify-content: flex-start;
  }

  .danger {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    min-height: 2.25rem;
    border: 1px solid var(--alert-danger-border);
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.75rem;
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
    font: 600 var(--text-size-xs) var(--app-font-display);
    cursor: pointer;
    transition: opacity 140ms ease;
  }

  .danger:hover:not(:disabled) {
    filter: brightness(1.06);
  }

  .danger:disabled {
    opacity: 0.6;
    cursor: progress;
  }

  .drawer-section {
    display: grid;
    gap: 0.55rem;
    border-top: 1px solid var(--divider-hairline);
    padding-top: 0.95rem;
  }

  .section-heading {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-muted);
  }

  h3 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-sm) var(--app-font-display);
  }

  .companion-block {
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.85rem;
    background: var(--surface-soft);
  }

  .time-value {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg) var(--app-font-display);
  }

  .audit-list {
    display: grid;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .audit-list li {
    display: grid;
    gap: 0.2rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.6rem 0.75rem;
    background: var(--surface-soft);
  }

  .audit-top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
    flex-wrap: wrap;
  }

  .audit-action {
    color: var(--text-strong);
    font: 600 var(--text-size-xs) var(--app-font-display);
  }

  .audit-when,
  .audit-detail {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .audit-detail {
    word-break: break-word;
  }

  .edit-form {
    display: grid;
    gap: 0.75rem;
  }

  .field {
    display: grid;
    gap: 0.3rem;
    color: var(--kanban-field-label);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .field b {
    color: var(--state-danger);
  }

  .field-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.65rem;
  }

  .edit-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.55rem;
    padding-top: 0.25rem;
  }

  .primary,
  .ghost {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-height: 2.35rem;
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 0.9rem;
    cursor: pointer;
    font: 600 var(--text-size-sm) var(--app-font-display);
    transition:
      background-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .primary {
    border: 0;
    background: var(--brand);
    color: var(--brand-fg);
  }

  .primary:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .primary:disabled,
  .ghost:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .ghost {
    border: 1px solid var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .ghost:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .ghost.small {
    min-height: 2rem;
    padding: 0.3rem 0.65rem;
    font-size: var(--text-size-xs);
    flex: 0 0 auto;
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
      padding-bottom: env(safe-area-inset-bottom);
    }

    .quick-actions,
    .field-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
