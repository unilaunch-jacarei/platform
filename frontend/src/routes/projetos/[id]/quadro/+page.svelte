<script lang="ts">
  import { goto } from "$app/navigation";
  import { enhance, type SubmitFunction } from "$app/forms";
  import { tick } from "svelte";
  import type { ActionData, PageData } from "./$types";
  import { type HomePriority as Priority } from "#lib/boards.ts";
  import Icon from "#lib/components/atoms/Icon/Icon.svelte";
  import Avatar from "#lib/components/social/Avatar/Avatar.svelte";
  import ProjetoHeader from "#lib/components/social/ProjetoHeader/ProjetoHeader.svelte";
  import TaskDrawer, {
    type DrawerTask
  } from "#lib/components/social/TaskDrawer/TaskDrawer.svelte";
  import { formatDate, formatTime } from "#lib/formatters.ts";
  import { projectMemberLabel, roleForProjeto } from "#lib/projeto.ts";
  import { sectionTabHref } from "#lib/shell.ts";

  let { data, form }: { data: PageData; form: ActionData } = $props();

  const priorityOptions: { value: Priority; label: string }[] = [
    { value: "low", label: "Baixa" },
    { value: "medium", label: "Média" },
    { value: "high", label: "Alta" },
    { value: "urgent", label: "Urgente" }
  ];
  const priorityLabels: Record<Priority, string> = {
    low: "Baixa",
    medium: "Média",
    high: "Alta",
    urgent: "Urgente"
  };

  let projeto = $derived(data.projeto);
  let columns = $derived(projeto?.columns ?? []);
  let members = $derived((projeto?.members ?? []).filter((member) => member.role !== "viewer"));
  let currentRole = $derived(projeto ? roleForProjeto(projeto, data.userId ?? null) : null);
  let canEditTasks = $derived(
    currentRole === "owner" || currentRole === "admin" || currentRole === "member"
  );

  let memberMap = $derived(
    new Map(
      (projeto?.members ?? []).map((member) => [
        member.userId,
        {
          userId: member.userId,
          label: projectMemberLabel(member.label, member.email, null)
        }
      ])
    )
  );

  let activeEntry = $derived(data.activeEntry ?? null);
  let pontoForThisProjeto = $derived(activeEntry !== null && activeEntry.boardId === projeto?.id);
  let startedAtMs = $derived(activeEntry ? new Date(activeEntry.startedAt).getTime() : null);
  let now = $state<number | null>(null);
  let clockAnnouncement = $state("");
  let clockPending = $state(false);

  $effect(() => {
    if (startedAtMs === null) {
      now = null;
      return;
    }
    now = Date.now();
    const interval = setInterval(() => {
      now = Date.now();
    }, 1000);
    return () => clearInterval(interval);
  });

  let elapsedSeconds = $derived.by(() => {
    if (!activeEntry || startedAtMs === null) return 0;
    if (now === null) return activeEntry.durationSeconds;
    return Math.max(0, Math.floor((now - startedAtMs) / 1000));
  });

  function formatClockDuration(totalSeconds: number) {
    return [
      Math.floor(totalSeconds / 3600),
      Math.floor((totalSeconds % 3600) / 60),
      totalSeconds % 60
    ]
      .map((unit) => String(unit).padStart(2, "0"))
      .join(":");
  }

  function formatDueDate(value: string | null) {
    if (!value) return null;
    const formatted = formatDate(value.length === 10 ? `${value}T00:00:00` : value, {
      day: "2-digit",
      month: "2-digit",
      year: undefined
    });
    return formatted === "—" ? null : formatted;
  }

  function memberLabel(member: { label: string; email: string; role: string }) {
    return projectMemberLabel(member.label, member.email, null);
  }

  const startWorkEnhance: SubmitFunction = () => {
    clockPending = true;
    return async ({ result, update }) => {
      await update();
      clockPending = false;
      if (result.type === "success") {
        clockAnnouncement = "Ponto iniciado.";
      }
    };
  };

  const stopWorkEnhance: SubmitFunction = () => {
    clockPending = true;
    return async ({ result, update }) => {
      await update();
      clockPending = false;
      if (result.type === "success") {
        clockAnnouncement = "Ponto encerrado.";
      }
    };
  };

  // --- Modal nativa <dialog> de nova Tarefa ---

  let newTaskDialog = $state<HTMLDialogElement | null>(null);
  let titleInput = $state<HTMLInputElement | null>(null);
  let isModalOpen = $state(false);
  let creating = $state(false);
  let newTaskColumn = $state("");
  let newTaskTitle = $state("");
  let newTaskDescription = $state("");
  let newTaskAssignee = $state("");
  let newTaskPriority = $state<Priority>("medium");
  let previouslyFocused: HTMLElement | null = null;

  function openModal(columnId: string) {
    newTaskColumn = columnId;
    newTaskTitle = "";
    newTaskDescription = "";
    newTaskAssignee = "";
    newTaskPriority = "medium";
    creating = false;
    isModalOpen = true;
    previouslyFocused =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
  }

  function closeModal() {
    if (creating) return;
    isModalOpen = false;
  }

  $effect(() => {
    const dialog = newTaskDialog;
    if (!dialog) return;
    if (isModalOpen) {
      if (!dialog.open) {
        dialog.showModal();
        titleInput?.focus();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  });

  function handleModalCancel(event: Event) {
    event.preventDefault();
    closeModal();
  }

  function handleModalClose() {
    if (isModalOpen) isModalOpen = false;
    const prev = previouslyFocused;
    previouslyFocused = null;
    if (prev && prev.isConnected) {
      prev.focus();
    }
  }

  function handleModalBackdropClick(event: MouseEvent) {
    if (event.target === newTaskDialog) {
      closeModal();
    }
  }

  const createEnhance: SubmitFunction = () => {
    creating = true;
    return async ({ result, update }) => {
      await update();
      creating = false;
      if (result.type === "success") {
        isModalOpen = false;
      }
    };
  };

  // --- Drag & drop entre colunas ---

  let draggingTaskId = $state<string | null>(null);
  let dropTarget = $state<string | null>(null);
  let moveForm = $state<HTMLFormElement | null>(null);
  let moveTaskId = $state("");
  let moveColumnId = $state("");

  function startDrag(event: DragEvent, taskId: string) {
    draggingTaskId = taskId;
    event.dataTransfer?.setData("text/plain", taskId);
    if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
  }

  function finishDrag() {
    draggingTaskId = null;
    dropTarget = null;
  }

  function allowDrop(event: DragEvent, columnId: string) {
    event.preventDefault();
    dropTarget = columnId;
  }

  async function moveTask(event: DragEvent, columnId: string) {
    event.preventDefault();
    const taskId = draggingTaskId ?? event.dataTransfer?.getData("text/plain");
    if (!taskId || !canEditTasks) {
      finishDrag();
      return;
    }
    const currentColumn = columns.find((column) =>
      column.tasks.some((task) => task.id === taskId)
    );
    if (currentColumn?.id === columnId) {
      finishDrag();
      return;
    }
    moveTaskId = taskId;
    moveColumnId = columnId;
    finishDrag();
    await tick();
    moveForm?.requestSubmit();
  }

  // --- Drawer da Tarefa (?tarefa=) ---

  let selectedTaskId = $derived(data.selectedTaskId ?? null);
  let selectedTask = $derived.by<DrawerTask | null>(() => {
    if (!projeto || !selectedTaskId) return null;
    for (const column of projeto.columns) {
      const task = column.tasks.find((item) => item.id === selectedTaskId);
      if (task) {
        return {
          id: task.id,
          title: task.title,
          description: task.description,
          columnId: column.id,
          columnName: column.name,
          assigneeId: task.assignee_id,
          priority: task.priority,
          dueDate: task.due_date
        };
      }
    }
    return null;
  });

  let drawerMembers = $derived(
    members.map((member) => ({ userId: member.userId, label: memberLabel(member) }))
  );

  function taskHref(taskId: string | null) {
    const base = sectionTabHref(projeto?.id ?? "", "quadro");
    return taskId ? `${base}?tarefa=${encodeURIComponent(taskId)}` : base;
  }

  async function closeTask() {
    await goto(taskHref(null), { reset: false });
  }
</script>

<svelte:head>
  <title>{projeto ? `${projeto.title} — Quadro` : "Projeto"} | UniLaunch</title>
  <meta name="description" content="Quadro do Projeto na UniLaunch." />
</svelte:head>

<div class="quadro-page">
  <span class="sr-only" role="status" aria-live="polite">{clockAnnouncement}</span>

  {#if form?.error}
    <p class="alert" role="alert">{form.error}</p>
  {:else if form?.message}
    <p class="notice" role="status">{form.message}</p>
  {/if}

  {#if data.unavailable}
    <section class="empty-state">
      <h1>Não foi possível carregar</h1>
      <p>O serviço está indisponível no momento. Tente novamente em instantes.</p>
    </section>
  {:else if data.notFound || !projeto}
    <section class="empty-state">
      <h1>Projeto não encontrado</h1>
      <p>
        Este Projeto não existe ou você não participa dele. Escolha outro Projeto no menu ao lado.
      </p>
    </section>
  {:else}
    <ProjetoHeader {projeto} active="quadro" role={currentRole}>
      {#snippet actions()}
        <div class="ponto-pill" class:running={Boolean(activeEntry)} class:here={pontoForThisProjeto}>
          {#if activeEntry}
            <span class="clock-dot" aria-hidden="true"></span>
            <div class="clock-copy">
              <strong class="clock-timer tabular-nums">{formatClockDuration(elapsedSeconds)}</strong>
              <span class="clock-sub">
                {#if pontoForThisProjeto}
                  desde {formatTime(activeEntry.startedAt)}
                {:else}
                  em {activeEntry.boardTitle ?? "outro Projeto"}
                {/if}
              </span>
            </div>
            <form method="POST" action="?/stop_work" use:enhance={stopWorkEnhance}>
              <button
                class="clock-btn stop"
                type="submit"
                disabled={clockPending}
                aria-busy={clockPending}
              >
                {clockPending ? "Encerrando…" : "Encerrar"}
              </button>
            </form>
          {:else if canEditTasks}
            <Icon name="clock" size={15} />
            <span class="clock-idle">Ponto</span>
            <form method="POST" action="?/start_work" use:enhance={startWorkEnhance}>
              <button
                class="clock-btn start"
                type="submit"
                disabled={clockPending}
                aria-busy={clockPending}
              >
                {clockPending ? "Iniciando…" : "Iniciar"}
              </button>
            </form>
          {/if}
        </div>
      {/snippet}
    </ProjetoHeader>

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

    <section class="board-scroll" aria-label="Quadro">
      <div
        class="board"
        style={`grid-template-columns: repeat(${Math.max(columns.length, 1)}, minmax(17rem, 1fr));`}
      >
        {#each columns as column (column.id)}
          <section
            class:drop-active={dropTarget === column.id && draggingTaskId !== null}
            class:in-progress={column.status === "in_progress"}
            class:done={column.status === "done"}
            class="board-column"
            ondragover={(event) => allowDrop(event, column.id)}
            ondragleave={() => (dropTarget = null)}
            ondrop={(event) => moveTask(event, column.id)}
            aria-labelledby={`${column.id}-heading`}
          >
            <header class="column-heading">
              <div class="heading-name">
                <i aria-hidden="true"></i>
                <h2 id={`${column.id}-heading`}>{column.name}</h2>
                <span class="column-count tabular-nums">{column.tasks.length}</span>
              </div>
              {#if canEditTasks}
                <button
                  class="add-card"
                  type="button"
                  aria-label={`Adicionar Tarefa em ${column.name}`}
                  onclick={() => openModal(column.id)}
                >
                  <Icon name="plus" size={16} />
                </button>
              {/if}
            </header>

            <div class="column-body">
              {#each column.tasks as task (task.id)}
                {@const assignee = task.assignee_id ? memberMap.get(task.assignee_id) ?? null : null}
                {@const due = formatDueDate(task.due_date)}
                <article
                  class="task-card priority-accent-{task.priority}"
                  class:dragging={draggingTaskId === task.id}
                  class:selected={selectedTaskId === task.id}
                  draggable={canEditTasks}
                  ondragstart={(event) => startDrag(event, task.id)}
                  ondragend={finishDrag}
                >
                  <a href={taskHref(task.id)} class="task-title">
                    {task.title}
                  </a>

                  {#if task.description}
                    <p class="task-description">{task.description}</p>
                  {/if}

                  <footer class="task-footer">
                    <div class="task-meta">
                      <span class="priority {task.priority}">
                        <Icon name="flag" size={12} />
                        <span>{priorityLabels[task.priority]}</span>
                      </span>
                      {#if due}
                        <span class="due tabular-nums">
                          <Icon name="calendar" size={12} />
                          <span>{due}</span>
                        </span>
                      {/if}
                    </div>

                    {#if task.assignee_id}
                      {@const label = assignee?.label ?? "Membro do Projeto"}
                      <a
                        class="assignee-avatar-link"
                        href={`/pessoas/${encodeURIComponent(task.assignee_id)}`}
                        aria-label={`Ver perfil de ${label}`}
                        title={label}
                      >
                        <Avatar name={label} size="xs" decorative />
                      </a>
                    {/if}
                  </footer>
                </article>
              {:else}
                <p class="column-empty">Nenhuma Tarefa.</p>
              {/each}
            </div>
          </section>
        {:else}
          <p class="column-empty">Este Quadro ainda não possui colunas.</p>
        {/each}
      </div>
    </section>
  {/if}
</div>

<dialog
  bind:this={newTaskDialog}
  class="task-modal"
  aria-labelledby="modal-title"
  oncancel={handleModalCancel}
  onclose={handleModalClose}
  onclick={handleModalBackdropClick}
>
  <form
    method="POST"
    action="?/create"
    autocomplete="off"
    use:enhance={createEnhance}
    class="task-form"
  >
    <input type="hidden" name="column_id" value={newTaskColumn} />
    <header>
      <h2 id="modal-title">Nova Tarefa</h2>
      <button
        type="button"
        class="modal-close"
        aria-label="Fechar"
        disabled={creating}
        onclick={closeModal}
      >
        <Icon name="x" size={16} />
      </button>
    </header>
    <label class="field">
      <span>Título <b aria-hidden="true">*</b></span>
      <input
        bind:this={titleInput}
        name="title"
        bind:value={newTaskTitle}
        placeholder="Nome da Tarefa…"
        maxlength="255"
        required
        autocomplete="off"
      />
    </label>
    <label class="field">
      <span>Descrição</span>
      <textarea
        name="description"
        bind:value={newTaskDescription}
        rows="3"
        placeholder="Descreva o contexto da Tarefa…"
        autocomplete="off"
      ></textarea>
    </label>
    <div class="field-grid">
      <label class="field">
        <span>Prioridade</span>
        <select name="priority" bind:value={newTaskPriority}>
          {#each priorityOptions as option (option.value)}
            <option value={option.value}>{option.label}</option>
          {/each}
        </select>
      </label>
      <label class="field">
        <span>Responsável</span>
        <select name="assignee_id" bind:value={newTaskAssignee}>
          <option value="">Sem responsável</option>
          {#each members as member (member.userId)}
            <option value={member.userId}>{memberLabel(member)}</option>
          {/each}
        </select>
      </label>
    </div>
    {#if form?.error}
      <p class="form-error" role="alert">{form.error}</p>
    {/if}
    <footer>
      <button class="cancel" type="button" disabled={creating} onclick={closeModal}>
        Cancelar
      </button>
      <button class="create" type="submit" disabled={creating} aria-busy={creating}>
        {creating ? "Criando…" : "Criar Tarefa"}
      </button>
    </footer>
  </form>
</dialog>

{#if projeto && selectedTask}
  <TaskDrawer
    task={selectedTask}
    {projeto}
    members={drawerMembers}
    columns={columns.map((column) => ({ id: column.id, name: column.name }))}
    {priorityOptions}
    {priorityLabels}
    audit={data.audit ?? []}
    loadingAudit={false}
    companionTime={data.companionTime ?? null}
    canEdit={canEditTasks}
    onClose={closeTask}
  />
{/if}

<style>
  .quadro-page {
    display: grid;
    align-content: start;
    gap: 1.15rem;
    min-width: 0;
  }

  .hidden-form {
    display: none;
  }

  .alert,
  .notice {
    margin: 0;
    border-radius: var(--app-radius-md);
    padding: 0.7rem 0.9rem;
    font-size: var(--text-size-sm);
  }

  .alert {
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
    border: 1px solid var(--alert-danger-border);
  }

  .notice {
    background: var(--alert-success-bg);
    color: var(--alert-success-fg);
    border: 1px solid var(--alert-success-border);
  }

  /* Controle compacto de Ponto no cabeçalho do Projeto */
  .ponto-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.55rem;
    border: 1px solid var(--border-default);
    border-radius: 999px;
    padding: 0.3rem 0.35rem 0.3rem 0.75rem;
    background: var(--surface-card);
    color: var(--text-muted);
  }

  .ponto-pill.running {
    border-color: var(--clock-stop-border);
  }

  .clock-dot {
    width: 0.5rem;
    height: 0.5rem;
    flex: 0 0 auto;
    border-radius: 50%;
    background: var(--clock-dot);
    box-shadow: 0 0 0 3px var(--clock-dot-ring);
    animation: clock-pulse 1.8s ease-in-out infinite;
  }

  @media (prefers-reduced-motion: reduce) {
    .clock-dot {
      animation: none;
    }
  }

  .clock-copy {
    display: grid;
    gap: 0.05rem;
    min-width: 0;
  }

  .clock-timer {
    color: var(--clock-value);
    font: 700 var(--text-size-sm)/1.1 var(--app-font-mono);
  }

  .clock-sub {
    color: var(--text-muted);
    font-size: 0.7rem;
    line-height: 1.1;
    max-width: 9rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .clock-idle {
    color: var(--text-body);
    font: 600 var(--text-size-xs) var(--app-font-display);
  }

  .clock-btn {
    min-height: 1.95rem;
    border: 1px solid transparent;
    border-radius: 999px;
    padding: 0.25rem 0.75rem;
    font: 600 var(--text-size-xs) var(--app-font-display);
    cursor: pointer;
    transition:
      background-color 140ms ease,
      opacity 140ms ease;
  }

  .clock-btn.start {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .clock-btn.start:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .clock-btn.stop {
    border-color: var(--clock-stop-border);
    background: var(--clock-stop-bg);
    color: var(--clock-stop-fg);
  }

  .clock-btn.stop:hover:not(:disabled) {
    background: var(--clock-stop-bg-hover);
  }

  .clock-btn:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .clock-btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  @keyframes clock-pulse {
    50% {
      opacity: 0.35;
    }
  }

  /* Scroll horizontal fluido com colunas confortáveis (>= 17rem / 272px) */
  .board-scroll {
    min-width: 0;
    max-width: 100%;
    overflow-x: auto;
    padding-bottom: 0.75rem;
    overscroll-behavior-x: contain;
  }

  .board {
    display: grid;
    gap: 1rem;
    align-items: start;
    min-width: 100%;
  }

  .board-column {
    min-width: 17rem;
    min-height: 30rem;
    border: 1px solid var(--kanban-col-border);
    border-radius: var(--app-radius-lg);
    background: var(--kanban-col-bg);
    transition:
      border-color 160ms ease,
      background-color 160ms ease;
  }

  .board-column.in-progress {
    border-color: var(--kanban-col-progress-border);
    background: var(--kanban-col-progress-bg);
  }

  .board-column.drop-active {
    border-color: var(--border-focus);
    box-shadow: inset 0 0 0 1px var(--border-focus);
  }

  .column-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0.85rem 0.75rem 0.55rem 0.95rem;
  }

  .heading-name {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    min-width: 0;
  }

  .heading-name i {
    width: 0.5rem;
    height: 0.5rem;
    flex: 0 0 auto;
    border-radius: 50%;
    background: var(--kanban-dot-default);
  }

  .board-column.in-progress .heading-name i {
    background: var(--brand-strong);
  }

  .board-column.done .heading-name i {
    background: var(--state-success);
  }

  .heading-name h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-sm)/1.3 var(--app-font-display);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .column-count {
    color: var(--text-subtle);
    font: 600 var(--text-size-xs) var(--app-font-display);
    line-height: 1;
  }

  .add-card {
    display: grid;
    width: 2rem;
    height: 2rem;
    flex: 0 0 auto;
    place-items: center;
    border: 0;
    border-radius: var(--app-radius-sm);
    padding: 0;
    background: transparent;
    color: var(--kanban-icon-fg);
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .add-card:hover {
    background: var(--kanban-add-bg);
    color: var(--kanban-add-hover-fg);
  }

  .add-card:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .column-body {
    display: grid;
    gap: 0.65rem;
    padding: 0.25rem 0.75rem 0.85rem;
  }

  .task-card {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
    box-sizing: border-box;
    padding: 0.85rem 0.9rem;
    border: 1px solid var(--kanban-card-border);
    border-left-width: 3px;
    border-radius: var(--app-radius-md);
    background: var(--kanban-card-bg);
    box-shadow: var(--kanban-card-shadow);
    cursor: grab;
    transition:
      opacity 140ms ease,
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .task-card.priority-accent-low {
    border-left-color: var(--priority-low);
  }
  .task-card.priority-accent-medium {
    border-left-color: var(--priority-medium);
  }
  .task-card.priority-accent-high {
    border-left-color: var(--priority-high);
  }
  .task-card.priority-accent-urgent {
    border-left-color: var(--priority-urgent);
  }

  .task-card:hover {
    border-color: var(--border-strong);
  }

  .task-card.selected {
    border-color: var(--border-focus);
  }

  .task-card.dragging {
    opacity: 0.35;
  }

  .task-title {
    color: var(--text-strong);
    font: 600 var(--text-size-sm)/1.4 var(--app-font-display);
    text-decoration: none;
    word-break: break-word;
    border-radius: var(--app-radius-xs);
  }

  .task-title:hover {
    color: var(--brand-strong);
    text-decoration: underline;
  }

  .task-title:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .task-description {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.45;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .task-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    margin-top: 0.25rem;
  }

  .task-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
    align-items: center;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .priority,
  .due {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    font-weight: 500;
  }

  .priority.low {
    color: var(--priority-low);
  }
  .priority.medium {
    color: var(--priority-medium);
  }
  .priority.high {
    color: var(--priority-high);
  }
  .priority.urgent {
    color: var(--priority-urgent);
  }

  .assignee-avatar-link {
    display: inline-flex;
    border-radius: 50%;
    flex: 0 0 auto;
    transition: transform 140ms ease;
  }

  .assignee-avatar-link:hover {
    transform: scale(1.06);
  }

  .assignee-avatar-link:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .column-empty {
    margin: 0;
    padding: 0.75rem 0.5rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.5rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 1.5rem;
    background: var(--surface-card);
  }

  .empty-state h1 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-xl) var(--app-font-display);
  }

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  /* Modal nativa <dialog> de nova Tarefa */
  .task-modal {
    width: min(34rem, calc(100vw - 2rem));
    max-height: calc(100dvh - 2rem);
    box-sizing: border-box;
    padding: 0;
    margin: auto;
    border: 1px solid var(--modal-border);
    border-radius: var(--app-radius-xl);
    background: var(--modal-bg);
    color: var(--foreground);
    box-shadow: var(--modal-shadow);
    overscroll-behavior: contain;
    overflow-y: auto;
  }

  .task-modal::backdrop {
    background: var(--scrim-bg);
    backdrop-filter: blur(4px);
  }

  .task-form {
    display: grid;
    gap: 0.9rem;
    padding: 1.35rem;
  }

  .task-modal header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .task-modal h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg) var(--app-font-display);
  }

  .modal-close {
    display: grid;
    place-items: center;
    width: 2rem;
    height: 2rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    background: transparent;
    color: var(--text-muted);
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .modal-close:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .modal-close:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .field {
    display: grid;
    gap: 0.35rem;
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
    gap: 0.75rem;
  }

  .field input,
  .field textarea,
  .field select {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--kanban-field-border);
    border-radius: var(--app-radius-sm);
    padding: 0.55rem 0.75rem;
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
    font: 500 var(--text-size-sm) var(--app-font-body);
  }

  .field select option {
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
  }

  .field input:focus-visible,
  .field textarea:focus-visible,
  .field select:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .field textarea {
    resize: vertical;
  }

  .form-error {
    margin: 0;
    color: var(--state-danger);
    font-size: var(--text-size-xs);
  }

  .task-form footer {
    display: flex;
    justify-content: flex-end;
    gap: 0.55rem;
    padding-top: 0.25rem;
  }

  .task-form footer button {
    min-height: 2.35rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 1rem;
    cursor: pointer;
    font: 600 var(--text-size-sm) var(--app-font-display);
    transition:
      background-color 140ms ease,
      opacity 140ms ease;
  }

  .task-form .cancel {
    border-color: var(--border-default);
    background: var(--surface-soft);
    color: var(--text-body);
  }

  .task-form .cancel:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .task-form .create {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .task-form .create:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .task-form footer button:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .task-form footer button:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  @media (max-width: 600px) {
    .field-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
