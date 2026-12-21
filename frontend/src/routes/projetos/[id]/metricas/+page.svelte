<script lang="ts">
  import { enhance } from '$app/forms';
  import type { PageData } from './$types';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import ProjetoHeader from '#lib/components/social/ProjetoHeader/ProjetoHeader.svelte';
  import { roleForProjeto } from '#lib/projeto.ts';
  import { formatDuration } from '#lib/atividade.ts';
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
    selecionada: 'Selecionada',
    rejeitada: 'Rejeitada'
  };

  let editandoVagaId = $state<string | null>(null);
  let novoConstraintVagaId = $state<string | null>(null);
  let novaVagaAberta = $state(false);
  let mostrarFormVaga = $derived(vagas.length === 0 || novaVagaAberta);
  let vagaEmEdicao = $derived(vagas.find((vaga) => vaga.id === editandoVagaId) ?? null);
  let vagaNovoConstraint = $derived(
    vagas.find((vaga) => vaga.id === novoConstraintVagaId) ?? null
  );

  function abrirEdicao(vaga: Vaga) {
    editandoVagaId = vaga.id;
    novoConstraintVagaId = null;
    novaVagaAberta = false;
  }

  function abrirNovoConstraint(vaga: Vaga) {
    novoConstraintVagaId = vaga.id;
    editandoVagaId = null;
    novaVagaAberta = false;
  }
</script>

<svelte:head>
  <title>{projeto ? `${projeto.title} — Métricas` : 'Métricas'} | UniLaunch</title>
  <meta name="description" content="Métricas do Projeto na UniLaunch." />
</svelte:head>

<main class="metricas-page">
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
    <ProjetoHeader projeto={projeto} active="metricas" {role} />

    <section class="summary-grid" aria-label="Progresso do Projeto">
      <dl class="stats">
        <div>
          <dt>Progresso</dt>
          <dd>{projeto.progress}%</dd>
          <span class="source">Fonte: Quadro (Tarefas concluídas)</span>
        </div>
        <div>
          <dt>Entregas</dt>
          <dd>{projeto.doneCount} de {projeto.taskCount}</dd>
          <span class="source">Fonte: Quadro (coluna Concluído)</span>
        </div>
        <div>
          <dt>Membros do Projeto</dt>
          <dd>{projeto.members.length}</dd>
          <span class="source">Fonte: Time do Projeto</span>
        </div>
        <div>
          <dt>Tempo do Companion</dt>
          <dd>
            {companionTime ? formatDuration(companionTime.totalDurationSeconds) : '—'}
          </dd>
          <span class="source">Fonte: Companion (nunca somado ao Ponto)</span>
        </div>
        <div>
          <dt>Tempo do Ponto</dt>
          <dd>{pontoTime ? formatDuration(pontoTime.totalDurationSeconds) : '—'}</dd>
          <span class="source">Fonte: Ponto (horas de Projeto, nunca somado ao Companion)</span>
        </div>
      </dl>
    </section>

    <section class="panel" aria-labelledby="entregas-membro">
      <h2 id="entregas-membro">Entregas por Membro do Projeto</h2>
      <p class="source-line">Fonte: Quadro — Tarefas concluídas por responsável.</p>
      {#if entregaRows.length === 0}
        <p class="empty">O Quadro deste Projeto ainda não possui Tarefas.</p>
      {:else}
        <div class="member-bars">
          {#each entregaRows as row (row.userId ?? 'sem-responsavel')}
            <div class="bar-row">
              <span class="bar-label">{row.label}</span>
              <div class="bar-track" aria-hidden="true">
                <i style={`width: ${row.progress}%`}></i>
              </div>
              <span class="bar-value">
                {row.doneCount}/{row.taskCount}
              </span>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <section class="panel" aria-labelledby="tarefas-por-coluna">
      <h2 id="tarefas-por-coluna">Tarefas por coluna</h2>
      <p class="source-line">Fonte: Quadro — distribuição das Tarefas por coluna.</p>
      {#if tarefasPorColuna.length === 0}
        <p class="empty">O Quadro deste Projeto ainda não possui colunas.</p>
      {:else}
        <div class="column-bars">
          {#each tarefasPorColuna as column (column.id)}
            <div class="bar-row">
              <span class="bar-label">{column.name}</span>
              <div class="bar-track" aria-hidden="true">
                <i style={`width: ${column.share}%`}></i>
              </div>
              <span class="bar-value">{column.count}</span>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <section class="panel" aria-labelledby="contratacao-candidatos">
      <h2 id="contratacao-candidatos">Candidatos à Contratação</h2>
      <p class="source-line">
        Fonte: Contratação — Candidaturas recebidas nas Vagas do Projeto. Selecionar um candidato
        o adiciona como <strong>Membro do Projeto</strong>.
      </p>
      {#if !isGerente && candidatos.length > 0}
        <p class="source-line">Somente o Gerente do Projeto seleciona candidatos.</p>
      {/if}

      {#if form?.error}
        <p class="feedback error" role="alert">{form.error}</p>
      {:else if form?.message}
        <p class="feedback success" role="status">{form.message}</p>
      {/if}

      {#if funnelSteps.length > 0}
        <ol class="funnel">
          {#each funnelSteps as step (step.key)}
            <li>
              <Chip tone={step.tone}>{step.label}</Chip>
              <strong>{step.count}</strong>
            </li>
          {/each}
        </ol>
      {/if}

      {#if candidatos.length === 0}
        <p class="empty">
          Nenhuma Candidatura recebida ainda. Quando um Desenvolvedor se candidatar a uma Vaga
          deste Projeto, ele aparece aqui.
        </p>
      {:else}
        <ul class="candidates">
          {#each candidatos as candidato (candidato.candidaturaId)}
            <li class="candidate">
              <div class="candidate-main">
                <span class="candidate-name">{candidato.candidateLabel}</span>
                {#if candidato.vagaTitulo}
                  <span class="candidate-vaga">Vaga: {candidato.vagaTitulo}</span>
                {/if}
                <Chip
                  tone={candidato.status === 'selecionada'
                    ? 'success'
                    : candidato.status === 'rejeitada'
                      ? 'danger'
                      : 'warning'}
                >
                  {candidato.status === 'selecionada'
                    ? 'Selecionado'
                    : (STATUS_LABELS[candidato.status] ?? candidato.status)}
                </Chip>
              </div>
              {#if isGerente && candidato.status === 'pendente'}
                <div class="candidate-actions">
                  <form method="POST" action="?/selecionar_candidatura" use:enhance>
                    <input type="hidden" name="candidatura_id" value={candidato.candidaturaId} />
                    <button type="submit" class="btn primary">Selecionar</button>
                  </form>
                  <form method="POST" action="?/rejeitar_candidatura" use:enhance>
                    <input type="hidden" name="candidatura_id" value={candidato.candidaturaId} />
                    <button type="submit" class="btn secondary">Rejeitar</button>
                  </form>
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
        <h2 id="vagas-contratacao">Vagas em Contratação</h2>
        <p class="source-line">
          Fonte: Contratação — Vagas e Constraints que aparecem na vitrine de Vagas
          (<a class="link" href="/oportunidades">Oportunidades</a>).
        </p>

        {#if vagas.length === 0}
          <p class="empty">
            Nenhuma Vaga publicada neste Projeto. Publique a primeira Vaga para receber
            Candidaturas de Desenvolvedores.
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
                      <Chip tone="brand">{formatPagamentoPorHora(vaga.pagamentoPorHora)}</Chip>
                      {#if formatPrazoDias(vaga.prazoDias)}
                        <Chip tone="info">Prazo: {formatPrazoDias(vaga.prazoDias)}</Chip>
                      {/if}
                      <Chip tone="neutral">{vaga.candidaturasCount} candidatura(s)</Chip>
                    </div>
                  </div>
                  {#if isGerente}
                    <div class="vaga-actions">
                      <button type="button" class="btn secondary" onclick={() => abrirEdicao(vaga)}>
                        Editar
                      </button>
                      <button
                        type="button"
                        class="btn secondary"
                        onclick={() => abrirNovoConstraint(vaga)}
                      >
                        {vaga.constraint ? 'Trocar Constraint' : 'Adicionar Constraint'}
                      </button>
                      <form method="POST" action="?/delete_vaga" use:enhance>
                        <input type="hidden" name="vaga_id" value={vaga.id} />
                        <button type="submit" class="btn danger">Remover</button>
                      </form>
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
                      <form method="POST" action="?/delete_constraint" use:enhance>
                        <input type="hidden" name="constraint_id" value={vaga.constraint.id} />
                        <button type="submit" class="btn link">Remover Constraint</button>
                      </form>
                    {/if}
                  </div>
                {:else}
                  <p class="empty">Sem Constraint nesta Vaga.</p>
                {/if}

                {#if isGerente && editandoVagaId === vaga.id}
                  <form method="POST" action="?/update_vaga" use:enhance class="vaga-form">
                    <input type="hidden" name="vaga_id" value={vaga.id} />
                    <label class="field">
                      <span>Título</span>
                      <input name="titulo" value={vaga.titulo} required maxlength="255" />
                    </label>
                    <label class="field">
                      <span>Descrição</span>
                      <textarea name="descricao" rows="2">{vaga.descricao ?? ''}</textarea>
                    </label>
                    <label class="field">
                      <span>Desafio</span>
                      <textarea name="desafio" rows="2">{vaga.desafio ?? ''}</textarea>
                    </label>
                    <div class="field-row">
                      <label class="field">
                        <span>Pessoas</span>
                        <input
                          name="quantidade_pessoas"
                          type="number"
                          min="1"
                          max="999"
                          value={vaga.quantidadePessoas}
                        />
                      </label>
                      <label class="field">
                        <span>Pagamento/hora (R$)</span>
                        <input
                          name="pagamento_por_hora"
                          type="number"
                          min="0"
                          value={vaga.pagamentoPorHora}
                        />
                      </label>
                      <label class="field">
                        <span>Prazo (dias)</span>
                        <input
                          name="prazo_dias"
                          type="number"
                          min="1"
                          max="3650"
                          value={vaga.prazoDias ?? ''}
                        />
                      </label>
                    </div>
                    <div class="form-actions">
                      <button type="submit" class="btn primary">Salvar Vaga</button>
                      <button
                        type="button"
                        class="btn secondary"
                        onclick={() => (editandoVagaId = null)}
                      >
                        Cancelar
                      </button>
                    </div>
                  </form>
                {/if}

                {#if isGerente && novoConstraintVagaId === vaga.id}
                  <form method="POST" action="?/add_constraint" use:enhance class="vaga-form">
                    <input type="hidden" name="vaga_id" value={vaga.id} />
                    <p class="form-hint">
                      {#if vaga.constraint}
                        Uma Vaga tem uma Constraint: remova a atual antes de adicionar outra.
                      {:else}
                        Escolha o tipo e preencha o que se aplica à Vaga.
                      {/if}
                    </p>
                    <div class="field-row">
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
                      <input name="constraint_dias" placeholder="seg, ter, qua, qui, sex" />
                    </label>
                    <label class="field">
                      <span>Descrição (opcional)</span>
                      <textarea name="constraint_descricao" rows="2"></textarea>
                    </label>
                    <div class="form-actions">
                      <button type="submit" class="btn primary">Salvar Constraint</button>
                      <button
                        type="button"
                        class="btn secondary"
                        onclick={() => (novoConstraintVagaId = null)}
                      >
                        Cancelar
                      </button>
                    </div>
                  </form>
                {/if}
              </li>
            {/each}
          </ul>
        {/if}

        {#if isGerente}
          {#if mostrarFormVaga}
            <form method="POST" action="?/create_vaga" use:enhance class="vaga-form nova-vaga">
              <h3>Publicar nova Vaga</h3>
              <label class="field">
                <span>Título</span>
                <input name="titulo" required maxlength="255" placeholder="Ex.: Dev Front-end" />
              </label>
              <label class="field">
                <span>Descrição</span>
                <textarea name="descricao" rows="2"></textarea>
              </label>
              <label class="field">
                <span>Desafio</span>
                <textarea name="desafio" rows="2" placeholder="O que a pessoa vai construir"></textarea>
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
              <div class="field-row">
                <label class="field">
                  <span>Constraint — tipo</span>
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
                <input name="constraint_dias" placeholder="seg, ter, qua, qui, sex" />
              </label>
              <label class="field">
                <span>Descrição da Constraint (opcional)</span>
                <textarea name="constraint_descricao" rows="2"></textarea>
              </label>
              <div class="form-actions">
                <button type="submit" class="btn primary">Publicar Vaga</button>
                {#if vagas.length > 0}
                  <button type="button" class="btn secondary" onclick={() => (novaVagaAberta = false)}>
                    Cancelar
                  </button>
                {/if}
              </div>
            </form>
          {:else}
            <button type="button" class="btn primary" onclick={() => (novaVagaAberta = true)}>
              Publicar nova Vaga
            </button>
          {/if}
        {/if}
      </section>
    {/if}

    <section class="panel" aria-labelledby="tempo-ponto">
      <h2 id="tempo-ponto">Tempo do Ponto no Projeto</h2>
      <p class="source-line">
        Fonte: <strong>Ponto</strong> — registros de horas do Projeto. O tempo do Companion é
        contado por Tarefa e nunca é somado a este número.
      </p>
      {#if pontoTime}
        <p class="total-line">
          Total do Ponto no Projeto:
          <strong>{formatDuration(pontoTime.totalDurationSeconds)}</strong>
          <span class="chip-note">(fonte: Ponto)</span>
        </p>
      {:else}
        <div class="neutral">
          <Chip tone="neutral">Fonte: Ponto</Chip>
          <p>Não foi possível carregar o tempo do Ponto deste Projeto no momento.</p>
        </div>
      {/if}
    </section>

    <section class="panel" aria-labelledby="tempo-companion">
      <h2 id="tempo-companion">Tempo do Companion por Tarefa</h2>
      <p class="source-line">
        Fonte: <strong>Companion</strong> — sessões por Tarefa. O Ponto é registrado por Projeto
        e nunca é somado a este tempo.
      </p>
      {#if companionTime && companionTime.tasks.length > 0}
        <ul class="companion-list">
          {#each companionTime.tasks as item (item.taskId ?? `removed-${item.taskTitle}`)}
            <li>
              <span class="companion-title">{item.taskTitle}</span>
              {#if item.columnName}
                <span class="companion-column">{item.columnName}</span>
              {/if}
              <span class="companion-value">{formatDuration(item.durationSeconds)}</span>
            </li>
          {/each}
        </ul>
        <p class="total-line">
          Total do Companion no Projeto:
          <strong>{formatDuration(companionTime.totalDurationSeconds)}</strong>
          <span class="chip-note">(fonte: Companion)</span>
        </p>
      {:else}
        <div class="neutral">
          <Chip tone="neutral">Fonte: Companion</Chip>
          <p>
            O Companion ainda não registrou sessões neste Projeto. O Ponto é registrado
            separadamente e nunca é somado ao tempo do Companion.
          </p>
        </div>
      {/if}
    </section>
  {/if}
</main>

<style>
  .metricas-page {
    display: grid;
    align-content: start;
    gap: 1.1rem;
  }

  .summary-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 0.75rem;
  }

  /* KPIs: 5 indicadores em grade folgada (3+2 em 1440px), com caption
     respirando em duas linhas em vez de 5 colunas apertadas. */
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr));
    gap: 0.75rem;
    margin: 0;
  }

  .stats div {
    display: grid;
    align-content: start;
    gap: 0.35rem;
    min-width: 0;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-md);
    padding: 0.9rem 1rem;
    background: var(--surface-card);
  }

  dt {
    color: var(--text-subtle);
    font: 700 0.64rem var(--app-font-display);
    letter-spacing: 0.08em;
    line-height: 1.3;
    text-transform: uppercase;
  }

  dd {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.35rem/1.15 var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .source {
    color: var(--text-subtle);
    font-size: 0.68rem;
    line-height: 1.45;
  }

  .panel {
    display: grid;
    gap: 0.6rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-lg);
    padding: 1rem;
    background: var(--surface-card);
  }

  .panel h2 {
    margin: 0;
    color: var(--text-strong);
    font: 700 0.95rem var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .source-line {
    margin: 0;
    color: var(--text-subtle);
    font-size: 0.7rem;
    line-height: 1.45;
  }

  .source-line strong {
    color: var(--text-body);
  }

  .member-bars,
  .column-bars {
    display: grid;
    gap: 0.5rem;
  }

  .bar-row {
    display: grid;
    grid-template-columns: 8rem minmax(0, 1fr) 3rem;
    align-items: center;
    gap: 0.6rem;
  }

  .bar-label {
    overflow: hidden;
    color: var(--text-body);
    font-size: 0.76rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .bar-track {
    height: 0.4rem;
    overflow: hidden;
    border-radius: 1rem;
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
    font-size: 0.76rem;
    font-weight: 700;
    text-align: right;
  }

  .funnel {
    display: grid;
    gap: 0.4rem;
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
    padding: 0.45rem 0.6rem;
    background: var(--surface-soft);
  }

  .funnel strong {
    color: var(--text-strong);
    font: 800 0.9rem var(--app-font-display);
  }

  .candidates {
    display: grid;
    gap: 0.35rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .candidates li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.76rem;
  }

  .candidate-name {
    color: var(--text-strong);
    font-weight: 700;
  }

  .candidate-vaga {
    color: var(--text-muted);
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
    gap: 0.55rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.45rem 0.6rem;
    background: var(--surface-soft);
  }

  .companion-title {
    overflow: hidden;
    color: var(--text-body);
    font-size: 0.78rem;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .companion-column {
    color: var(--text-subtle);
    font-size: 0.68rem;
  }

  .companion-value {
    color: var(--text-strong);
    font: 800 0.78rem var(--app-font-display);
  }

  .total-line {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.76rem;
  }

  .total-line strong {
    color: var(--text-strong);
  }

  .chip-note {
    color: var(--text-subtle);
  }

  .neutral {
    display: grid;
    gap: 0.5rem;
  }

  .neutral p {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.78rem;
    line-height: 1.5;
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.78rem;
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

  .link {
    color: var(--brand-strong);
    font-weight: 700;
    text-decoration: none;
  }

  .link:hover {
    text-decoration: underline;
  }

  .feedback {
    margin: 0;
    border-radius: var(--app-radius-md);
    padding: 0.5rem 0.7rem;
    font-size: 0.74rem;
    font-weight: 600;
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

  .candidates {
    display: grid;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .candidate {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.5rem 0.6rem;
    background: var(--surface-soft);
  }

  .candidate-main {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.76rem;
  }

  .candidate-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .candidate-note {
    color: var(--text-subtle);
    font-size: 0.7rem;
  }

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-height: 2.25rem;
    border: 1px solid transparent;
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.7rem;
    font: 700 0.72rem var(--app-font-display);
    cursor: pointer;
  }

  .btn.primary {
    background: var(--brand);
    color: var(--brand-fg);
  }

  .btn.primary:hover {
    background: var(--brand-strong);
  }

  .btn.secondary {
    border-color: var(--border-default);
    background: transparent;
    color: var(--text-body);
  }

  .btn.secondary:hover {
    background: var(--surface-hover);
  }

  .btn.danger {
    border-color: var(--alert-danger-border);
    background: var(--alert-danger-bg);
    color: var(--alert-danger-fg);
  }

  .btn.link {
    border: none;
    background: transparent;
    color: var(--brand-strong);
    padding: 0.2rem 0.3rem;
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
    gap: 0.55rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .vaga-item {
    display: grid;
    gap: 0.45rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-sm);
    padding: 0.65rem;
    background: var(--surface-soft);
  }

  .vaga-head {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .vaga-title {
    display: grid;
    gap: 0.25rem;
    min-width: 0;
  }

  .vaga-title strong {
    color: var(--text-strong);
    font: 700 0.86rem var(--app-font-display);
  }

  .vaga-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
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
    font-size: 0.76rem;
    line-height: 1.45;
    white-space: pre-line;
  }

  .vaga-descricao {
    color: var(--text-muted);
  }

  .constraint-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
  }

  .constraint-label {
    color: var(--text-subtle);
    font: 700 0.62rem var(--app-font-display);
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .vaga-form {
    display: grid;
    gap: 0.5rem;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    padding: 0.75rem;
    background: var(--surface-card);
  }

  .vaga-form h3 {
    margin: 0;
    color: var(--text-strong);
    font: 700 0.82rem var(--app-font-display);
  }

  .form-hint {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.7rem;
  }

  .field-row {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.5rem;
  }

  .field {
    display: grid;
    gap: 0.2rem;
    color: var(--text-muted);
    font-size: 0.68rem;
  }

  .field input,
  .field select,
  .field textarea {
    width: 100%;
    box-sizing: border-box;
    border: 1px solid var(--border-default);
    border-radius: var(--app-radius-sm);
    padding: 0.4rem 0.5rem;
    background: var(--surface-input);
    color: var(--text-body);
    font: inherit;
    font-size: 0.74rem;
  }

  .field input:focus-visible,
  .field select:focus-visible,
  .field textarea:focus-visible {
    outline: none;
    box-shadow: var(--focus-ring);
  }

  .form-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }

  @media (max-width: 700px) {
    .stats {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (max-width: 900px) {
    .bar-row {
      grid-template-columns: 6rem minmax(0, 1fr) 2.5rem;
    }
  }
</style>
