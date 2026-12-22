<script lang="ts">
  import { enhance, type SubmitFunction } from '$app/forms';
  import { tick } from 'svelte';
  import type { PageData } from './$types';
  import Icon from '#lib/components/atoms/Icon/Icon.svelte';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import ConfirmDialog from '#lib/components/social/ConfirmDialog/ConfirmDialog.svelte';
  import ProjetoHeader from '#lib/components/social/ProjetoHeader/ProjetoHeader.svelte';
  import { formatDuration } from '#lib/formatters.ts';
  import { roleForProjeto } from '#lib/projeto.ts';
  import {
    buildEntregaRowsByMember,
    buildFunnelSteps,
    type BoardCompanionTime,
    type BoardPontoTime
  } from '#lib/metricas.ts';
  import {
    formatPagamentoPorHora,
    formatPrazoDias,
    formatQuantidadePessoas,
    type Vaga
  } from '#lib/vagas.ts';

  const CONSTRAINT_TIPOS = [
    { value: 'dedicacao_exclusiva_horas_dia', label: 'Dedicação exclusiva (h/dia)' },
    { value: 'horario_fixo', label: 'Horário fixo' },
    { value: 'outra', label: 'Outra restrição' }
  ];

  let { data, form }: { data: PageData; form: { message?: string; error?: string } | null } =
    $props();

  let projeto = $derived(data.projeto);
  let role = $derived(projeto ? roleForProjeto(projeto, data.userId ?? null) : null);
  let isGerente = $derived(role === 'owner' || role === 'admin');
  let columns = $derived(projeto?.columns ?? []);
  let companionTime = $derived<BoardCompanionTime | null>(data.companionTime ?? null);
  let pontoTime = $derived<BoardPontoTime | null>(data.pontoTime ?? null);
  let entregaRows = $derived(projeto ? buildEntregaRowsByMember(projeto) : []);
  let funnelSteps = $derived(buildFunnelSteps(data.candidaturas ?? []));
  let candidatos = $derived(data.candidatos ?? []);
  let vagas = $derived(data.vagas ?? []);
  let vagasDisponiveis = $derived(data.vagasDisponiveis === true);
  let tarefasPorColuna = $derived(
    columns.map((column) => ({
      id: column.id,
      name: column.name,
      count: column.tasks.length,
      share: projeto?.taskCount
        ? Math.round((column.tasks.length / projeto.taskCount) * 100)
        : 0
    }))
  );

  const STATUS_LABELS: Record<string, string> = {
    pendente: 'Aguardando análise',
    selecionada: 'Selecionado',
    rejeitada: 'Rejeitada'
  };

  // --- Pending states ---
  let savingVaga = $state(false);
  let savingConstraint = $state(false);
  let selectingId = $state<string | null>(null);

  // --- Modais sob demanda (<dialog>) para Vagas e Constraints ---
  type VagaModalMode = 'create' | 'edit' | null;
  let vagaDialog = $state<HTMLDialogElement | null>(null);
  let vagaModalMode = $state<VagaModalMode>(null);
  let editingVaga = $state<Vaga | null>(null);

  let constraintDialog = $state<HTMLDialogElement | null>(null);
  let constraintVaga = $state<Vaga | null>(null);

  let previouslyFocused: HTMLElement | null = null;

  function captureFocus() {
    previouslyFocused =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
  }

  function restoreFocus() {
    const prev = previouslyFocused;
    previouslyFocused = null;
    if (prev && prev.isConnected) prev.focus();
  }

  function openNovaVaga() {
    captureFocus();
    editingVaga = null;
    vagaModalMode = 'create';
  }

  function openEditarVaga(vaga: Vaga) {
    captureFocus();
    editingVaga = vaga;
    vagaModalMode = 'edit';
  }

  function closeVagaModal() {
    if (savingVaga) return;
    vagaModalMode = null;
  }

  $effect(() => {
    const dialog = vagaDialog;
    if (!dialog) return;
    if (vagaModalMode !== null) {
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  });

  function openConstraintModal(vaga: Vaga) {
    captureFocus();
    constraintVaga = vaga;
  }

  function closeConstraintModal() {
    if (savingConstraint) return;
    constraintVaga = null;
  }

  $effect(() => {
    const dialog = constraintDialog;
    if (!dialog) return;
    if (constraintVaga !== null) {
      if (!dialog.open) dialog.showModal();
    } else if (dialog.open) {
      dialog.close();
    }
  });

  const vagaEnhance: SubmitFunction = () => {
    savingVaga = true;
    return async ({ result, update }) => {
      await update();
      savingVaga = false;
      if (result.type === 'success') {
        vagaModalMode = null;
      }
    };
  };

  const constraintEnhance: SubmitFunction = () => {
    savingConstraint = true;
    return async ({ result, update }) => {
      await update();
      savingConstraint = false;
      if (result.type === 'success') {
        constraintVaga = null;
      }
    };
  };

  function selectEnhance(candidaturaId: string): SubmitFunction {
    return () => {
      selectingId = candidaturaId;
      return async ({ update }) => {
        await update();
        selectingId = null;
      };
    };
  }

  // --- Confirmações destrutivas (ConfirmDialog) ---
  type PendingConfirm =
    | { kind: 'delete_vaga'; id: string; label: string }
    | { kind: 'delete_constraint'; id: string; label: string }
    | { kind: 'rejeitar_candidatura'; id: string; label: string };

  let pendingConfirm = $state<PendingConfirm | null>(null);
  let confirmOpen = $state(false);
  let confirmBusy = $state(false);
  let confirmForm = $state<HTMLFormElement | null>(null);

  function askConfirm(item: PendingConfirm) {
    pendingConfirm = item;
    confirmOpen = true;
  }

  async function executeConfirm() {
    if (!pendingConfirm || !confirmForm) return;
    confirmBusy = true;
    await tick();
    confirmForm.requestSubmit();
  }

  const confirmAction = $derived(
    pendingConfirm?.kind === 'delete_vaga'
      ? '?/delete_vaga'
      : pendingConfirm?.kind === 'delete_constraint'
        ? '?/delete_constraint'
        : '?/rejeitar_candidatura'
  );

  const confirmFieldName = $derived(
    pendingConfirm?.kind === 'delete_vaga'
      ? 'vaga_id'
      : pendingConfirm?.kind === 'delete_constraint'
        ? 'constraint_id'
        : 'candidatura_id'
  );

  const confirmMeta = $derived.by(() => {
    if (!pendingConfirm) {
      return { title: '', description: '', label: 'Confirmar' };
    }
    if (pendingConfirm.kind === 'delete_vaga') {
      return {
        title: 'Remover Vaga?',
        description: `A Vaga “${pendingConfirm.label}” será removida da vitrine e do Projeto.`,
        label: 'Remover Vaga'
      };
    }
    if (pendingConfirm.kind === 'delete_constraint') {
      return {
        title: 'Remover Constraint?',
        description: `A restrição “${pendingConfirm.label}” será removida desta Vaga.`,
        label: 'Remover Constraint'
      };
    }
    return {
      title: 'Rejeitar Candidatura?',
      description: `A Candidatura de ${pendingConfirm.label} será marcada como rejeitada.`,
      label: 'Rejeitar'
    };
  });

  const confirmEnhance: SubmitFunction = () => {
    confirmBusy = true;
    return async ({ update }) => {
      await update();
      confirmBusy = false;
      confirmOpen = false;
      pendingConfirm = null;
    };
  };
</script>

<svelte:head>
  <title>{projeto ? `${projeto.title} — Métricas` : 'Métricas'} | UniLaunch</title>
  <meta name="description" content="Métricas do Projeto na UniLaunch." />
</svelte:head>

<div class="metricas-page">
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
    <ProjetoHeader {projeto} active="metricas" {role} />

    {#if form?.error}
      <p class="feedback error" role="alert">{form.error}</p>
    {:else if form?.message}
      <p class="feedback success" role="status">{form.message}</p>
    {/if}

    <!-- Grade equilibrada de KPIs (3 colunas, HTML semântico válido) -->
    <section class="kpi-grid" aria-label="Resumo do Projeto">
      <article class="kpi-card">
        <div class="kpi-head">
          <Icon name="circle-check" size={16} />
          <span class="kpi-label">Progresso</span>
        </div>
        <p class="kpi-value tabular-nums">{projeto.progress}%</p>
        <p class="kpi-source">Tarefas concluídas no Quadro</p>
      </article>

      <article class="kpi-card">
        <div class="kpi-head">
          <Icon name="board" size={16} />
          <span class="kpi-label">Entregas</span>
        </div>
        <p class="kpi-value tabular-nums">{projeto.doneCount} de {projeto.taskCount}</p>
        <p class="kpi-source">Na coluna Concluído</p>
      </article>

      <article class="kpi-card">
        <div class="kpi-head">
          <Icon name="users" size={16} />
          <span class="kpi-label">Time</span>
        </div>
        <p class="kpi-value tabular-nums">{projeto.members.length}</p>
        <p class="kpi-source">
          {projeto.members.length === 1 ? 'Membro do Projeto' : 'Membros do Projeto'}
        </p>
      </article>
    </section>

    <!-- Fontes de tempo separadas e lado a lado (ADR 0001) -->
    <section class="time-grid" aria-label="Tempo registrado por fonte">
      <article class="panel time-card" aria-labelledby="tempo-ponto">
        <header class="time-head">
          <span class="time-icon ponto" aria-hidden="true">
            <Icon name="clock" size={18} />
          </span>
          <div>
            <h2 id="tempo-ponto">Tempo do Ponto</h2>
            <p class="source-line">Registro manual por Projeto</p>
          </div>
          <Chip tone="brand">Ponto</Chip>
        </header>
        {#if pontoTime}
          <p class="time-total tabular-nums">{formatDuration(pontoTime.totalDurationSeconds)}</p>
          <p class="source-line tabular-nums">
            {pontoTime.entriesCount === 1
              ? '1 registro contabilizado'
              : `${pontoTime.entriesCount} registros contabilizados`}
          </p>
        {:else}
          <p class="empty">Não foi possível carregar o tempo do Ponto no momento.</p>
        {/if}
      </article>

      <article class="panel time-card" aria-labelledby="tempo-companion">
        <header class="time-head">
          <span class="time-icon companion" aria-hidden="true">
            <Icon name="laptop" size={18} />
          </span>
          <div>
            <h2 id="tempo-companion">Tempo do Companion</h2>
            <p class="source-line">Sessões por Tarefa</p>
          </div>
          <Chip tone="social">Companion</Chip>
        </header>
        {#if companionTime}
          <p class="time-total tabular-nums">
            {formatDuration(companionTime.totalDurationSeconds)}
          </p>
          {#if companionTime.tasks.length > 0}
            <ul class="companion-list">
              {#each companionTime.tasks as item (item.taskId ?? `removed-${item.taskTitle}`)}
                <li>
                  <span class="companion-title">{item.taskTitle}</span>
                  {#if item.columnName}
                    <span class="companion-column">{item.columnName}</span>
                  {/if}
                  <span class="companion-value tabular-nums">
                    {formatDuration(item.durationSeconds)}
                  </span>
                </li>
              {/each}
            </ul>
          {:else}
            <p class="empty">Nenhuma sessão registrada neste Projeto.</p>
          {/if}
        {:else}
          <p class="empty">Não foi possível carregar o tempo do Companion no momento.</p>
        {/if}
      </article>
    </section>

    <div class="charts-grid">
      <section class="panel" aria-labelledby="entregas-membro">
        <h2 id="entregas-membro">Entregas por Membro</h2>
        <p class="source-line">Tarefas concluídas por responsável</p>
        {#if entregaRows.length === 0}
          <p class="empty">O Quadro deste Projeto ainda não possui Tarefas.</p>
        {:else}
          <div class="bars-list">
            {#each entregaRows as row (row.userId ?? 'sem-responsavel')}
              <div class="bar-row">
                <span class="bar-label" title={row.label}>{row.label}</span>
                <div class="bar-track" aria-hidden="true">
                  <i style={`width: ${row.progress}%`}></i>
                </div>
                <span class="bar-value tabular-nums">
                  {row.doneCount}/{row.taskCount}
                </span>
              </div>
            {/each}
          </div>
        {/if}
      </section>

      <section class="panel" aria-labelledby="tarefas-por-coluna">
        <h2 id="tarefas-por-coluna">Tarefas por coluna</h2>
        <p class="source-line">Distribuição atual no Quadro</p>
        {#if tarefasPorColuna.length === 0}
          <p class="empty">O Quadro deste Projeto ainda não possui colunas.</p>
        {:else}
          <div class="bars-list">
            {#each tarefasPorColuna as column (column.id)}
              <div class="bar-row">
                <span class="bar-label" title={column.name}>{column.name}</span>
                <div class="bar-track" aria-hidden="true">
                  <i style={`width: ${column.share}%`}></i>
                </div>
                <span class="bar-value tabular-nums">{column.count}</span>
              </div>
            {/each}
          </div>
        {/if}
      </section>
    </div>

    <section class="panel" aria-labelledby="contratacao-candidatos">
      <header class="panel-head">
        <div>
          <h2 id="contratacao-candidatos">Candidaturas</h2>
          <p class="source-line">
            Selecionar um candidato o adiciona automaticamente ao time do Projeto.
          </p>
        </div>
      </header>

      {#if funnelSteps.length > 0}
        <ol class="funnel">
          {#each funnelSteps as step (step.key)}
            <li>
              <Chip tone={step.tone}>{step.label}</Chip>
              <strong class="tabular-nums">{step.count}</strong>
            </li>
          {/each}
        </ol>
      {/if}

      {#if candidatos.length === 0}
        <p class="empty">
          Nenhuma Candidatura recebida ainda. Quando um Desenvolvedor se candidatar a uma Vaga, ele
          aparece aqui.
        </p>
      {:else}
        <ul class="candidates">
          {#each candidatos as candidato (candidato.candidaturaId)}
            <li class="candidate">
              <div class="candidate-main">
                <span class="candidate-name">{candidato.candidateLabel}</span>
                {#if candidato.vagaTitulo}
                  <span class="candidate-vaga">{candidato.vagaTitulo}</span>
                {/if}
                <Chip
                  tone={candidato.status === 'selecionada'
                    ? 'success'
                    : candidato.status === 'rejeitada'
                      ? 'danger'
                      : 'warning'}
                >
                  {STATUS_LABELS[candidato.status] ?? candidato.status}
                </Chip>
              </div>
              {#if isGerente && candidato.status === 'pendente'}
                <div class="candidate-actions">
                  <form
                    method="POST"
                    action="?/selecionar_candidatura"
                    use:enhance={selectEnhance(candidato.candidaturaId)}
                  >
                    <input type="hidden" name="candidatura_id" value={candidato.candidaturaId} />
                    <button
                      type="submit"
                      class="btn primary"
                      disabled={selectingId === candidato.candidaturaId}
                      aria-busy={selectingId === candidato.candidaturaId}
                    >
                      {selectingId === candidato.candidaturaId ? 'Selecionando…' : 'Selecionar'}
                    </button>
                  </form>
                  <button
                    type="button"
                    class="btn secondary"
                    onclick={() =>
                      askConfirm({
                        kind: 'rejeitar_candidatura',
                        id: candidato.candidaturaId,
                        label: candidato.candidateLabel
                      })}
                  >
                    Rejeitar
                  </button>
                </div>
              {:else if candidato.status === 'selecionada'}
                <span class="candidate-note">Membro do Projeto</span>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </section>

    {#if vagasDisponiveis}
      <section class="panel" aria-labelledby="vagas-contratacao">
        <header class="panel-head">
          <div>
            <h2 id="vagas-contratacao">Vagas em Contratação</h2>
            <p class="source-line">
              Publicadas na vitrine de <a class="link" href="/oportunidades">Oportunidades</a>.
            </p>
          </div>
          {#if isGerente}
            <button type="button" class="btn primary" onclick={openNovaVaga}>
              <Icon name="plus" size={15} />
              <span>Publicar Vaga</span>
            </button>
          {/if}
        </header>

        {#if vagas.length === 0}
          <p class="empty">
            Nenhuma Vaga publicada neste Projeto. Publique a primeira Vaga para receber
            Candidaturas.
          </p>
        {:else}
          <ul class="vaga-list">
            {#each vagas as vaga (vaga.id)}
              <li class="vaga-item">
                <div class="vaga-head">
                  <div class="vaga-title">
                    <strong>{vaga.titulo}</strong>
                    <div class="vaga-chips">
                      <Chip tone="neutral">{formatQuantidadePessoas(vaga.quantidadePessoas)}</Chip>
                      <Chip tone="brand">
                        <span class="tabular-nums">
                          {formatPagamentoPorHora(vaga.pagamentoPorHora)}
                        </span>
                      </Chip>
                      {#if formatPrazoDias(vaga.prazoDias)}
                        <Chip tone="info">Prazo: {formatPrazoDias(vaga.prazoDias)}</Chip>
                      {/if}
                      <Chip tone="neutral">
                        <span class="tabular-nums">
                          {vaga.candidaturasCount === 1
                            ? '1 candidatura'
                            : `${vaga.candidaturasCount} candidaturas`}
                        </span>
                      </Chip>
                    </div>
                  </div>
                  {#if isGerente}
                    <div class="vaga-actions">
                      <button
                        type="button"
                        class="btn secondary"
                        onclick={() => openEditarVaga(vaga)}
                      >
                        <Icon name="edit" size={14} />
                        <span>Editar</span>
                      </button>
                      <button
                        type="button"
                        class="btn secondary"
                        onclick={() => openConstraintModal(vaga)}
                      >
                        {vaga.constraint ? 'Trocar Constraint' : 'Constraint'}
                      </button>
                      <button
                        type="button"
                        class="btn danger"
                        onclick={() =>
                          askConfirm({
                            kind: 'delete_vaga',
                            id: vaga.id,
                            label: vaga.titulo
                          })}
                      >
                        <Icon name="trash" size={14} />
                        <span>Remover</span>
                      </button>
                    </div>
                  {/if}
                </div>

                {#if vaga.desafio}
                  <p class="vaga-desafio"><strong>Desafio:</strong> {vaga.desafio}</p>
                {/if}
                {#if vaga.descricao}
                  <p class="vaga-descricao">{vaga.descricao}</p>
                {/if}

                {#if vaga.constraint}
                  <div class="constraint-row">
                    <span class="constraint-label">Constraint</span>
                    <Chip tone="warning">{vaga.constraint.rotulo}</Chip>
                    {#if isGerente}
                      <button
                        type="button"
                        class="btn link"
                        onclick={() =>
                          askConfirm({
                            kind: 'delete_constraint',
                            id: vaga.constraint!.id,
                            label: vaga.constraint!.rotulo
                          })}
                      >
                        Remover Constraint
                      </button>
                    {/if}
                  </div>
                {:else}
                  <p class="empty">Sem Constraint nesta Vaga.</p>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}
      </section>
    {/if}
  {/if}
</div>

<!-- Modal sob demanda: Criar / Editar Vaga -->
<dialog
  bind:this={vagaDialog}
  class="form-modal"
  aria-labelledby="vaga-modal-title"
  oncancel={(e) => {
    e.preventDefault();
    closeVagaModal();
  }}
  onclose={() => {
    vagaModalMode = null;
    restoreFocus();
  }}
  onclick={(e) => {
    if (e.target === vagaDialog) closeVagaModal();
  }}
>
  {#if vagaModalMode === 'edit' && editingVaga}
    <form
      method="POST"
      action="?/update_vaga"
      autocomplete="off"
      use:enhance={vagaEnhance}
      class="modal-form"
    >
      <header class="modal-header">
        <h2 id="vaga-modal-title">Editar Vaga</h2>
        <button type="button" class="modal-close" aria-label="Fechar" onclick={closeVagaModal}>
          <Icon name="x" size={16} />
        </button>
      </header>
      <input type="hidden" name="vaga_id" value={editingVaga.id} />
      <label class="field">
        <span>Título</span>
        <input name="titulo" value={editingVaga.titulo} required maxlength="255" autocomplete="off" />
      </label>
      <label class="field">
        <span>Descrição</span>
        <textarea name="descricao" rows="2" autocomplete="off">{editingVaga.descricao ?? ''}</textarea>
      </label>
      <label class="field">
        <span>Desafio</span>
        <textarea name="desafio" rows="2" autocomplete="off">{editingVaga.desafio ?? ''}</textarea>
      </label>
      <div class="field-row">
        <label class="field">
          <span>Pessoas</span>
          <input
            name="quantidade_pessoas"
            type="number"
            min="1"
            max="999"
            value={editingVaga.quantidadePessoas}
          />
        </label>
        <label class="field">
          <span>Pagamento/hora (R$)</span>
          <input
            name="pagamento_por_hora"
            type="number"
            min="0"
            value={editingVaga.pagamentoPorHora}
          />
        </label>
        <label class="field">
          <span>Prazo (dias)</span>
          <input
            name="prazo_dias"
            type="number"
            min="1"
            max="3650"
            value={editingVaga.prazoDias ?? ''}
          />
        </label>
      </div>
      <footer class="form-actions">
        <button type="button" class="btn secondary" disabled={savingVaga} onclick={closeVagaModal}>
          Cancelar
        </button>
        <button type="submit" class="btn primary" disabled={savingVaga} aria-busy={savingVaga}>
          {savingVaga ? 'Salvando…' : 'Salvar Vaga'}
        </button>
      </footer>
    </form>
  {:else if vagaModalMode === 'create'}
    <form
      method="POST"
      action="?/create_vaga"
      autocomplete="off"
      use:enhance={vagaEnhance}
      class="modal-form"
    >
      <header class="modal-header">
        <h2 id="vaga-modal-title">Publicar nova Vaga</h2>
        <button type="button" class="modal-close" aria-label="Fechar" onclick={closeVagaModal}>
          <Icon name="x" size={16} />
        </button>
      </header>
      <label class="field">
        <span>Título</span>
        <input
          name="titulo"
          required
          maxlength="255"
          placeholder="Ex.: Dev Front-end…"
          autocomplete="off"
        />
      </label>
      <label class="field">
        <span>Descrição</span>
        <textarea name="descricao" rows="2" placeholder="Responsabilidades da Vaga…" autocomplete="off"></textarea>
      </label>
      <label class="field">
        <span>Desafio</span>
        <textarea name="desafio" rows="2" placeholder="O que a pessoa vai construir…" autocomplete="off"></textarea>
      </label>
      <div class="field-row">
        <label class="field">
          <span>Pessoas</span>
          <input name="quantidade_pessoas" type="number" min="1" max="999" value="1" />
        </label>
        <label class="field">
          <span>Pagamento/hora (R$)</span>
          <input name="pagamento_por_hora" type="number" min="0" value="0" />
        </label>
        <label class="field">
          <span>Prazo (dias)</span>
          <input name="prazo_dias" type="number" min="1" max="3650" />
        </label>
      </div>
      <div class="field-row constraint-fields">
        <label class="field">
          <span>Constraint</span>
          <select name="constraint_tipo">
            {#each CONSTRAINT_TIPOS as tipo (tipo.value)}
              <option value={tipo.value}>{tipo.label}</option>
            {/each}
          </select>
        </label>
        <label class="field">
          <span>Horas por dia</span>
          <input name="constraint_horas" type="number" min="1" max="24" />
        </label>
        <label class="field">
          <span>Início</span>
          <input name="constraint_inicio" type="time" />
        </label>
        <label class="field">
          <span>Fim</span>
          <input name="constraint_fim" type="time" />
        </label>
      </div>
      <label class="field">
        <span>Dias da semana (opcional)</span>
        <input name="constraint_dias" placeholder="seg, ter, qua, qui, sex…" autocomplete="off" />
      </label>
      <label class="field">
        <span>Descrição da Constraint (opcional)</span>
        <textarea name="constraint_descricao" rows="2" autocomplete="off"></textarea>
      </label>
      <footer class="form-actions">
        <button type="button" class="btn secondary" disabled={savingVaga} onclick={closeVagaModal}>
          Cancelar
        </button>
        <button type="submit" class="btn primary" disabled={savingVaga} aria-busy={savingVaga}>
          {savingVaga ? 'Publicando…' : 'Publicar Vaga'}
        </button>
      </footer>
    </form>
  {/if}
</dialog>

<!-- Modal sob demanda: Adicionar / Trocar Constraint -->
<dialog
  bind:this={constraintDialog}
  class="form-modal"
  aria-labelledby="constraint-modal-title"
  oncancel={(e) => {
    e.preventDefault();
    closeConstraintModal();
  }}
  onclose={() => {
    constraintVaga = null;
    restoreFocus();
  }}
  onclick={(e) => {
    if (e.target === constraintDialog) closeConstraintModal();
  }}
>
  {#if constraintVaga}
    <form
      method="POST"
      action="?/add_constraint"
      autocomplete="off"
      use:enhance={constraintEnhance}
      class="modal-form"
    >
      <header class="modal-header">
        <h2 id="constraint-modal-title">Constraint — {constraintVaga.titulo}</h2>
        <button
          type="button"
          class="modal-close"
          aria-label="Fechar"
          onclick={closeConstraintModal}
        >
          <Icon name="x" size={16} />
        </button>
      </header>
      <input type="hidden" name="vaga_id" value={constraintVaga.id} />
      <p class="form-hint">
        {#if constraintVaga.constraint}
          Uma Vaga tem uma Constraint. Remova a atual antes de salvar outra.
        {:else}
          Escolha o tipo de dedicação e preencha os campos aplicáveis.
        {/if}
      </p>
      <div class="field-row constraint-fields">
        <label class="field">
          <span>Tipo</span>
          <select name="constraint_tipo">
            {#each CONSTRAINT_TIPOS as tipo (tipo.value)}
              <option value={tipo.value}>{tipo.label}</option>
            {/each}
          </select>
        </label>
        <label class="field">
          <span>Horas por dia</span>
          <input name="constraint_horas" type="number" min="1" max="24" />
        </label>
        <label class="field">
          <span>Início</span>
          <input name="constraint_inicio" type="time" />
        </label>
        <label class="field">
          <span>Fim</span>
          <input name="constraint_fim" type="time" />
        </label>
      </div>
      <label class="field">
        <span>Dias da semana (opcional)</span>
        <input name="constraint_dias" placeholder="seg, ter, qua, qui, sex…" autocomplete="off" />
      </label>
      <label class="field">
        <span>Descrição (opcional)</span>
        <textarea name="constraint_descricao" rows="2" autocomplete="off"></textarea>
      </label>
      <footer class="form-actions">
        <button
          type="button"
          class="btn secondary"
          disabled={savingConstraint}
          onclick={closeConstraintModal}
        >
          Cancelar
        </button>
        <button
          type="submit"
          class="btn primary"
          disabled={savingConstraint}
          aria-busy={savingConstraint}
        >
          {savingConstraint ? 'Salvando…' : 'Salvar Constraint'}
        </button>
      </footer>
    </form>
  {/if}
</dialog>

<!-- Form oculto acionado pelo ConfirmDialog -->
<form
  bind:this={confirmForm}
  method="POST"
  action={confirmAction}
  use:enhance={confirmEnhance}
  class="hidden-form"
  aria-hidden="true"
  tabindex="-1"
>
  <input type="hidden" name={confirmFieldName} value={pendingConfirm?.id ?? ''} />
</form>

<ConfirmDialog
  bind:open={confirmOpen}
  title={confirmMeta.title}
  description={confirmMeta.description}
  confirmLabel={confirmMeta.label}
  cancelLabel="Cancelar"
  variant="destructive"
  busy={confirmBusy}
  onConfirm={executeConfirm}
  onCancel={() => {
    pendingConfirm = null;
  }}
/>

<style>
  .metricas-page {
    display: grid;
    align-content: start;
    gap: 1.15rem;
    min-width: 0;
  }

  .hidden-form {
    display: none;
  }

  /* Grade equilibrada de 3 KPIs (sem card órfão) */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.85rem;
  }

  .kpi-card {
    display: grid;
    align-content: start;
    gap: 0.35rem;
    min-width: 0;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1rem 1.15rem;
    background: var(--surface-card);
  }

  .kpi-head {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-muted);
  }

  .kpi-label {
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-display);
  }

  .kpi-value {
    margin: 0;
    color: var(--text-strong);
    font: 800 var(--text-size-2xl)/1.15 var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .kpi-source {
    margin: 0;
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  /* Ponto e Companion lado a lado */
  .time-grid,
  .charts-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0.85rem;
  }

  .panel {
    display: grid;
    align-content: start;
    gap: 0.7rem;
    min-width: 0;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1.1rem 1.15rem;
    background: var(--surface-card);
  }

  .panel-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .panel h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-lg) var(--app-font-display);
    letter-spacing: -0.015em;
  }

  .source-line {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.45;
  }

  .time-card {
    gap: 0.85rem;
  }

  .time-head {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    align-items: center;
    gap: 0.7rem;
  }

  .time-icon {
    display: grid;
    place-items: center;
    width: 2.25rem;
    height: 2.25rem;
    border-radius: var(--app-radius-md);
  }

  .time-icon.ponto {
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .time-icon.companion {
    background: var(--social-accent-soft);
    color: var(--social-accent);
  }

  .time-total {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.65rem/1.1 var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .bars-list {
    display: grid;
    gap: 0.6rem;
  }

  .bar-row {
    display: grid;
    grid-template-columns: minmax(6rem, 9rem) minmax(0, 1fr) minmax(3.5rem, auto);
    align-items: center;
    gap: 0.75rem;
  }

  .bar-label {
    overflow: hidden;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .bar-track {
    height: 0.45rem;
    overflow: hidden;
    border-radius: 999px;
    background: var(--project-progress-track);
  }

  .bar-track i {
    display: block;
    height: 100%;
    border-radius: inherit;
    background: var(--project-progress-bar);
  }

  .bar-value {
    color: var(--text-strong);
    font: 700 var(--text-size-xs) var(--app-font-display);
    text-align: right;
    white-space: nowrap;
  }

  .funnel {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .funnel li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.7rem;
    background: var(--surface-soft);
  }

  .funnel strong {
    color: var(--text-strong);
    font: 800 var(--text-size-sm) var(--app-font-display);
  }

  .candidates {
    display: grid;
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .candidate {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.65rem 0.8rem;
    background: var(--surface-soft);
  }

  .candidate-main {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    font-size: var(--text-size-sm);
  }

  .candidate-name {
    color: var(--text-strong);
    font-weight: 600;
  }

  .candidate-vaga {
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .candidate-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  .candidate-note {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .companion-list {
    display: grid;
    gap: 0.4rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .companion-list li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 0.6rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.7rem;
    background: var(--surface-soft);
  }

  .companion-title {
    overflow: hidden;
    color: var(--text-body);
    font-size: var(--text-size-xs);
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .companion-column {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .companion-value {
    color: var(--text-strong);
    font: 700 var(--text-size-xs) var(--app-font-display);
    white-space: nowrap;
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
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

  .link {
    color: var(--brand-strong);
    font-weight: 600;
    text-decoration: none;
  }

  .link:hover {
    text-decoration: underline;
  }

  .feedback {
    margin: 0;
    border-radius: var(--app-radius-md);
    padding: 0.65rem 0.85rem;
    font-size: var(--text-size-sm);
    font-weight: 500;
  }

  .feedback.error {
    border: 1px solid var(--alert-danger-border);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
  }

  .feedback.success {
    border: 1px solid var(--alert-success-border);
    background: var(--alert-success-bg);
    color: var(--alert-success-fg);
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.35rem;
    min-height: 2.2rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.8rem;
    font: 600 var(--text-size-xs) var(--app-font-display);
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .btn:disabled {
    opacity: 0.65;
    cursor: progress;
  }

  .btn.primary {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.primary:hover:not(:disabled) {
    background: var(--brand-strong);
  }

  .btn.secondary {
    border-color: var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .btn.secondary:hover:not(:disabled) {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .btn.danger {
    border-color: var(--alert-danger-border);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
  }

  .btn.danger:hover:not(:disabled) {
    filter: brightness(1.06);
  }

  .btn.link {
    border: none;
    background: transparent;
    color: var(--brand-strong);
    padding: 0.2rem 0.35rem;
    min-height: auto;
  }

  .btn.link:hover {
    text-decoration: underline;
  }

  .btn:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .vaga-list {
    display: grid;
    gap: 0.65rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .vaga-item {
    display: grid;
    gap: 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    padding: 0.85rem 0.95rem;
    background: var(--surface-soft);
  }

  .vaga-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.6rem;
  }

  .vaga-title {
    display: grid;
    gap: 0.35rem;
    min-width: 0;
  }

  .vaga-title strong {
    color: var(--text-strong);
    font: 700 var(--text-size-body) var(--app-font-display);
  }

  .vaga-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .vaga-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
  }

  .vaga-desafio,
  .vaga-descricao {
    margin: 0;
    color: var(--text-body);
    font-size: var(--text-size-sm);
    line-height: 1.5;
    white-space: pre-line;
  }

  .vaga-descricao {
    color: var(--text-muted);
  }

  .constraint-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
  }

  .constraint-label {
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-display);
  }

  /* Modais nativas <dialog> */
  .form-modal {
    width: min(38rem, calc(100vw - 2rem));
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

  .form-modal::backdrop {
    background: var(--scrim-bg);
    backdrop-filter: blur(4px);
  }

  .modal-form {
    display: grid;
    gap: 0.85rem;
    padding: 1.35rem;
  }

  .modal-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
  }

  .modal-header h2 {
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
  }

  .modal-close:hover {
    background: var(--surface-hover);
    color: var(--text-strong);
  }

  .modal-close:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .form-hint {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .field-row {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.6rem;
  }

  .constraint-fields {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .field {
    display: grid;
    gap: 0.3rem;
    color: var(--kanban-field-label);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .field input,
  .field select,
  .field textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--kanban-field-border);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.65rem;
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
    font: 500 var(--text-size-sm) var(--app-font-body);
  }

  .field select option {
    background-color: var(--kanban-select-bg);
    color: var(--kanban-select-fg);
  }

  .field input:focus-visible,
  .field select:focus-visible,
  .field textarea:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .form-actions {
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
    padding-top: 0.25rem;
  }

  @media (max-width: 900px) {
    .time-grid,
    .charts-grid {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  @media (max-width: 640px) {
    .kpi-grid {
      grid-template-columns: minmax(0, 1fr);
    }

    .field-row,
    .constraint-fields {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
