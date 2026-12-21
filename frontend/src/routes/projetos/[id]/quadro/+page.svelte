<script lang="ts">
  import { enhance, type SubmitFunction } from "$app/forms";
  import { tick } from "svelte";
  import type { ActionData, PageData } from "./$types";
  import { boardProgress, type HomePriority as Priority } from "#lib/boards.ts";
  import ProjectCard from "#lib/components/social/ProjectCard/ProjectCard.svelte";
  import { formatCicloJornada, projectMemberLabel } from "#lib/projeto.ts";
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
  let members = $derived(
    (projeto?.members ?? []).filter((member) => member.role !== "viewer")
  );
  let currentRole = $derived(projeto?.roleFor(data.userId) ?? null);
  let canEditTasks = $derived(
    currentRole === "owner" || currentRole === "admin" || currentRole === "member"
  );
  let progress = $derived(projeto ? boardProgress(projeto.columns) : 0);
  let ciclo = $derived(formatCicloJornada(projeto?.state));

  let activeEntry = $derived(data.activeEntry ?? null);
  let startedAtMs = $derived(
    activeEntry ? new Date(activeEntry.startedAt).getTime() : null
  );
  let now = $state<number | null>(null);

  $effect(() => {
    if (startedAtMs === null) return;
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

  function formatDuration(totalSeconds: number) {
    return [Math.floor(totalSeconds / 3600), Math.floor((totalSeconds % 3600) / 60), totalSeconds % 60]
      .map((unit) => String(unit).padStart(2, "0"))
      .join(":");
  }

  function formatClock(value: string) {
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? "--:--"
      : parsed.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  }

  function formatDueDate(value: string | null) {
    if (!value) return null;
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
      ? null
      : parsed.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
  }

  function memberLabel(member: { label: string; email: string; role: string }) {
    return projectMemberLabel(member.label, member.email, null);
  }

  let isModalOpen = $state(false);
  let newTaskColumn = $state("");
  let newTaskTitle = $state("");
  let newTaskDescription = $state("");
  let newTaskAssignee = $state("");
  let newTaskPriority = $state<Priority>("medium");
  let draggingTaskId = $state<string | null>(null);
  let dropTarget = $state<string | null>(null);
  let moveForm = $state<HTMLFormElement | null>(null);
  let moveTaskId = $state("");
  let moveColumnId = $state("");

  function openModal(columnId: string) {
    newTaskColumn = columnId;
    newTaskTitle = "";
    newTaskDescription = "";
    newTaskAssignee = "";
    newTaskPriority = "medium";
    isModalOpen = true;
  }

  function closeModal() {
    isModalOpen = false;
  }

  const createEnhance: SubmitFunction = () => async ({ result, update }) => {
    if (result.type === "success") {
      closeModal();
      await update();
    }
  };

  function submitAssignee(event: Event) {
    const select = event.currentTarget as HTMLSelectElement;
    select.form?.requestSubmit();
  }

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
    if (!taskId) {
      finishDrag();
      return;
    }
    moveTaskId = taskId;
    moveColumnId = columnId;
    finishDrag();
    await tick();
    moveForm?.requestSubmit();
  }
</script>

<svelte:head>
  <title>{projeto ? `${projeto.title} — Quadro` : "Projeto"} | UniLaunch</title>
  <meta name="description" content="Quadro do Projeto na UniLaunch." />
</svelte:head>

<main class="quadro-page">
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
        Este Projeto não existe ou você não participa dele. Escolha outro Projeto no menu ao
        lado.
      </p>
    </section>
  {:else}
    <header class="project-header">
      <div class="project-title">
        <p class="eyebrow">
          <a href="/">Início</a> <span aria-hidden="true">/</span> Projeto
        </p>
        <h1>{projeto.title}</h1>
        {#if projeto.description}
          <p class="description">{projeto.description}</p>
        {/if}
      </div>

      <nav class="section-tabs" aria-label="Seções do Projeto">
        <a
          href={sectionTabHref(projeto.id, "quadro")}
          class="tab active"
          aria-current="page"
        >
          Quadro
        </a>
        <a href={sectionTabHref(projeto.id, "metricas")} class="tab">Métricas</a>
      </nav>
    </header>

    <section class="overview" aria-label="Resumo do Projeto">
      <div class="overview-card">
        <span class="kicker">Estado do Projeto</span>
        <ProjectCard
          title={projeto.title}
          description={projeto.description ?? undefined}
          status={ciclo.label}
          statusTone={ciclo.tone}
          {progress}
        />
      </div>

      <div class="overview-card work-clock" class:running={activeEntry !== null}>
        <span class="kicker">Ponto</span>
        {#if activeEntry}
          <span class="clock-dot" aria-hidden="true"></span>
          <div class="clock-text">
            <strong aria-live="polite">{formatDuration(elapsedSeconds)}</strong>
            <span>
              em {activeEntry.boardTitle ?? projeto.title} desde {formatClock(
                activeEntry.startedAt
              )}
            </span>
          </div>
          <form method="POST" action="?/stop_work" use:enhance>
            <button class="clock-action stop" type="submit">Encerrar trabalho</button>
          </form>
        {:else}
          <p class="clock-idle">Nenhum Ponto aberto.</p>
        {/if}
      </div>
    </section>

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
        style={`grid-template-columns: repeat(${Math.max(columns.length, 1)}, minmax(15rem, 1fr));`}
      >
        {#each columns as column (column.id)}
          <section
            class:drop-active={dropTarget === column.id && draggingTaskId !== null}
            class:in-progress={column.status === "in_progress"}
            class="board-column"
            ondragover={(event) => allowDrop(event, column.id)}
            ondragleave={() => (dropTarget = null)}
            ondrop={(event) => moveTask(event, column.id)}
            aria-labelledby={`${column.id}-heading`}
          >
            <header class="column-heading">
              <div class="heading-name">
                <i></i>
                <h2 id={`${column.id}-heading`}>{column.name}</h2>
                <span>{column.tasks.length}</span>
              </div>
              {#if canEditTasks}
                <button
                  class="add-card"
                  type="button"
                  aria-label={`Adicionar Tarefa em ${column.name}`}
                  onclick={() => openModal(column.id)}
                >
                  +
                </button>
              {/if}
            </header>

            <div class="column-body">
              {#each column.tasks as task (task.id)}
                <article
                  class:dragging={draggingTaskId === task.id}
                  class="task-card"
                  draggable="true"
                  ondragstart={(event) => startDrag(event, task.id)}
                  ondragend={finishDrag}
                >
                  <header class="task-header">
                    <h3>{task.title}</h3>
                    {#if canEditTasks}
                      <form method="POST" action="?/delete" use:enhance class="task-delete">
                        <input type="hidden" name="task_id" value={task.id} />
                        <button type="submit" aria-label={`Excluir ${task.title}`} title="Excluir">
                          ×
                        </button>
                      </form>
                    {/if}
                  </header>
                  {#if task.description}
                    <p class="task-description">{task.description}</p>
                  {/if}
                  {#if canEditTasks}
                    <form method="POST" action="?/assign" use:enhance class="task-assignee">
                      <input type="hidden" name="task_id" value={task.id} />
                      <label>
                        <span class="sr-only">Responsável por {task.title}</span>
                        <select
                          name="assignee_id"
                          value={task.assignee_id ?? ""}
                          onchange={submitAssignee}
                          aria-label={`Responsável por ${task.title}`}
                        >
                          <option value="">Sem responsável</option>
                          {#each members as member (member.userId)}
                            <option value={member.userId}>{memberLabel(member)}</option>
                          {/each}
                        </select>
                      </label>
                    </form>
                  {/if}
                  <div class="task-meta">
                    <span class={`priority ${task.priority}`}>
                      Prioridade: {priorityLabels[task.priority]}
                    </span>
                    {#if formatDueDate(task.due_date)}
                      <span>Prazo: {formatDueDate(task.due_date)}</span>
                    {/if}
                  </div>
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
</main>

{#if isModalOpen}
  <button
    class="modal-backdrop"
    type="button"
    aria-label="Fechar nova Tarefa"
    onclick={closeModal}
  ></button>
  <dialog open class="task-modal" aria-labelledby="modal-title">
    <form method="POST" action="?/create" use:enhance={createEnhance} class="task-form">
      <input type="hidden" name="column_id" value={newTaskColumn} />
      <header>
        <h2 id="modal-title">Nova Tarefa</h2>
        <button type="button" aria-label="Fechar" onclick={closeModal}>×</button>
      </header>
      <label class="field full">
        <span>Título <b>*</b></span>
        <input
          name="title"
          bind:value={newTaskTitle}
          placeholder="Nome da Tarefa"
          maxlength="255"
          required
        />
      </label>
      <label class="field full">
        <span>Descrição</span>
        <textarea
          name="description"
          bind:value={newTaskDescription}
          rows="3"
          placeholder="Descreva a Tarefa..."
        ></textarea>
      </label>
      <label class="field full">
        <span>Prioridade</span>
        <select name="priority" bind:value={newTaskPriority}>
          {#each priorityOptions as option (option.value)}
            <option value={option.value}>{option.label}</option>
          {/each}
        </select>
      </label>
      <label class="field full">
        <span>Responsável</span>
        <select name="assignee_id" bind:value={newTaskAssignee}>
          <option value="">Sem responsável</option>
          {#each members as member (member.userId)}
            <option value={member.userId}>{memberLabel(member)}</option>
          {/each}
        </select>
      </label>
      {#if form?.error}
        <p class="form-error" role="alert">{form.error}</p>
      {/if}
      <footer>
        <button class="cancel" type="button" onclick={closeModal}>Cancelar</button>
        <button class="create" type="submit">Criar Tarefa</button>
      </footer>
    </form>
  </dialog>
{/if}

<style>
  .quadro-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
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
    font-size: 0.82rem;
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

  .project-header {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .eyebrow {
    margin: 0 0 0.2rem;
    color: var(--text-subtle);
    font: 700 0.66rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .eyebrow a {
    color: var(--text-muted);
    text-decoration: none;
  }

  h1 {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.45rem var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .description {
    margin: 0.2rem 0 0;
    max-width: 34rem;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .section-tabs {
    display: inline-flex;
    gap: 0.25rem;
    border: 1px solid var(--border-default);
    border-radius: 0.85rem;
    padding: 0.2rem;
    background: var(--surface-panel);
  }

  .tab {
    border-radius: 0.65rem;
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

  .overview {
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    gap: 0.75rem;
  }

  .overview-card {
    display: grid;
    align-content: start;
    gap: 0.5rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 0.85rem;
    background: var(--surface-card);
  }

  .kicker {
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .work-clock {
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
  }

  .clock-idle {
    grid-column: 1 / -1;
    margin: 0;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .clock-dot {
    width: 0.55rem;
    height: 0.55rem;
    border-radius: 50%;
    background: var(--clock-dot);
    box-shadow: 0 0 0 4px var(--clock-dot-ring);
    animation: clock-pulse 1.8s ease-in-out infinite;
  }

  .clock-text {
    display: grid;
    gap: 0.1rem;
    min-width: 0;
  }

  .clock-text strong {
    color: var(--clock-value);
    font: 700 0.95rem var(--app-font-mono);
    letter-spacing: 0.04em;
  }

  .clock-text span {
    overflow: hidden;
    color: var(--text-muted);
    font-size: 0.7rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .clock-action {
    border: 1px solid transparent;
    border-radius: 0.8rem;
    padding: 0.5rem 0.8rem;
    font: 700 0.74rem var(--app-font-display);
    cursor: pointer;
  }

  .clock-action.stop {
    border-color: var(--clock-stop-border);
    background: var(--clock-stop-bg);
    color: var(--clock-stop-fg);
  }

  .clock-action.stop:hover {
    background: var(--clock-stop-bg-hover);
  }

  @keyframes clock-pulse {
    50% {
      opacity: 0.35;
    }
  }

  .board-scroll {
    overflow-x: auto;
    padding-bottom: 0.5rem;
  }

  .board {
    display: grid;
    gap: 1rem;
    align-items: start;
  }

  .board-column {
    min-height: 36rem;
    border: 1px solid var(--kanban-col-border);
    border-radius: 1.1rem;
    background: var(--kanban-col-bg);
    transition: border-color 0.18s, background 0.18s;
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
    padding: 0.7rem 0.8rem 0.4rem;
  }

  .heading-name {
    display: flex;
    align-items: center;
    gap: 0.55rem;
  }

  .heading-name i {
    width: 0.6rem;
    height: 0.6rem;
    border-radius: 50%;
    background: var(--kanban-dot-default);
  }

  .heading-name h2 {
    margin: 0;
    color: var(--text-strong);
    font: 800 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .heading-name span {
    display: grid;
    width: 1.45rem;
    height: 1.45rem;
    place-items: center;
    border-radius: 50%;
    background: var(--kanban-add-bg);
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .add-card {
    display: grid;
    width: 1.9rem;
    height: 1.9rem;
    place-items: center;
    border: 0;
    border-radius: 50%;
    padding: 0;
    background: transparent;
    color: var(--kanban-icon-fg);
    cursor: pointer;
    font-size: 1.25rem;
    line-height: 1;
  }

  .add-card:hover {
    background: var(--kanban-add-bg);
    color: var(--kanban-add-hover-fg);
  }

  .column-body {
    display: grid;
    gap: 0.6rem;
    padding: 0.6rem;
  }

  .task-card {
    display: flex;
    min-height: 5.5rem;
    box-sizing: border-box;
    flex-direction: column;
    padding: 0.95rem;
    border: 1px solid var(--kanban-card-border);
    border-radius: 1rem;
    background: var(--kanban-card-bg);
    box-shadow: var(--kanban-card-shadow);
    cursor: grab;
    transition: opacity 0.15s;
  }

  .task-card.dragging {
    opacity: 0.28;
  }

  .task-header {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .task-header h3 {
    margin: 0 0 0.4rem;
    color: var(--text-strong);
    font: 700 0.9rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .task-delete button {
    border: 0;
    padding: 0;
    background: transparent;
    color: var(--kanban-icon-fg);
    cursor: pointer;
    font-size: 1.05rem;
    line-height: 1;
  }

  .task-delete button:hover {
    color: var(--state-danger);
  }

  .task-description {
    margin: 0 0 0.4rem;
    color: var(--text-muted);
    font-size: 0.72rem;
  }

  .task-assignee {
    margin: 0.25rem 0 0.5rem;
  }

  .task-assignee select {
    width: 100%;
    border: 1px solid var(--kanban-select-border);
    border-radius: 0.6rem;
    padding: 0.35rem 0.5rem;
    background: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
    font: 600 0.7rem var(--app-font-display);
  }

  .task-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.6rem;
    align-items: center;
    margin-top: auto;
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .priority {
    font-weight: 700;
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

  .column-empty {
    margin: 0;
    padding: 0.7rem;
    color: var(--text-muted);
    font-size: 0.78rem;
  }

  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip: rect(0 0 0 0);
    white-space: nowrap;
  }

  .empty-state {
    display: grid;
    justify-items: start;
    gap: 0.4rem;
    border: 1px dashed var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 1.1rem;
    background: var(--surface-card);
  }

  .empty-state p {
    margin: 0;
    max-width: 36rem;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .modal-backdrop {
    position: fixed;
    z-index: 40;
    inset: 0;
    border: 0;
    background: var(--scrim-bg);
    backdrop-filter: blur(6px);
    cursor: default;
  }

  .task-modal {
    position: fixed;
    z-index: 41;
    top: 50%;
    left: 50%;
    width: min(38rem, calc(100vw - 2rem));
    max-height: calc(100dvh - 2rem);
    box-sizing: border-box;
    overflow-y: auto;
    transform: translate(-50%, -50%);
    border: 1px solid var(--modal-border);
    border-radius: 1.15rem;
    padding: 1.6rem;
    background: var(--modal-bg);
    color: var(--foreground);
    box-shadow: var(--modal-shadow);
  }

  .task-modal header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 1.2rem;
  }

  .task-modal h2 {
    margin: 0;
    font: 800 1.15rem var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .task-modal header button {
    display: grid;
    width: 2rem;
    height: 2rem;
    place-items: center;
    border: 0;
    padding: 0;
    background: transparent;
    color: var(--kanban-icon-fg);
    cursor: pointer;
    font-size: 1.5rem;
    line-height: 1;
  }

  .field {
    display: grid;
    gap: 0.45rem;
    color: var(--kanban-field-label);
    font-size: 0.76rem;
    font-weight: 700;
  }

  .field.full {
    margin-bottom: 1rem;
  }

  .field b {
    color: var(--state-danger);
  }

  .field input,
  .field textarea,
  .field select {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--kanban-field-border);
    border-radius: var(--kanban-input-radius);
    padding: 0.65rem 0.85rem;
    background: var(--kanban-field-bg);
    color: var(--foreground);
    font: 500 0.88rem var(--app-font-display);
  }

  .field textarea {
    resize: vertical;
  }

  .form-error {
    margin: 0 0 1rem;
    color: var(--state-danger);
    font-size: 0.8rem;
  }

  .task-form footer {
    display: flex;
    justify-content: flex-end;
    gap: 0.6rem;
  }

  .task-form footer button {
    border: 0;
    border-radius: 0.9rem;
    padding: 0.62rem 1rem;
    cursor: pointer;
    font: 700 0.82rem var(--app-font-display);
  }

  .task-form .cancel {
    background: var(--kanban-add-bg);
    color: var(--text-body);
  }

  .task-form .create {
    background: var(--brand);
    color: var(--brand-fg);
  }

  @media (max-width: 900px) {
    .overview {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
