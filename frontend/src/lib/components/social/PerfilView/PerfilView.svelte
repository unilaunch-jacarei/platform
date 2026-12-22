<script lang="ts">
  import { invalidate } from '$app/navigation';
  import Avatar from '#lib/components/social/Avatar/Avatar.svelte';
  import Chip from '#lib/components/social/Chip/Chip.svelte';
  import PostComposer from '#lib/components/social/PostComposer/PostComposer.svelte';
  import PresenceDot from '#lib/components/social/PresenceDot/PresenceDot.svelte';
  import SeguirConexao from '#lib/components/social/SeguirConexao/SeguirConexao.svelte';
  import Button from '#lib/components/atoms/Button/Button.svelte';
  import Icon from '#lib/components/atoms/Icon/Icon.svelte';
  import type { ProjetoOption } from '#lib/projeto.ts';
  import {
    SOCIAL_HISTORY_DEPENDENCY,
    SOCIAL_HISTORY_PAGE_SIZE,
    type SocialHistory
  } from '#lib/social.ts';
  import { papelContaDescricao, papelContaLabel } from '#lib/papel-conta.ts';
  import { buildConexoesSeccoes, type ConexoesResumo } from '#lib/conexoes.ts';
  import { raridadeLabel, raridadeTone } from '#lib/badges.ts';
  import {
    cosmeticoCoverClass,
    cosmeticoEffectClass,
    cosmeticoFrameClass,
    cosmeticoTitleClass
  } from '#lib/cosmeticos.ts';
  import { formatDate, formatDuration, formatNumber, formatRelativeTime } from '#lib/formatters.ts';
  import {
    estadoProjetoLabel,
    estadoProjetoTone,
    mapPerfilPresenceState,
    PERFIL_ABAS,
    perfilAtividadeHref,
    perfilAtividadeResumo,
    roleProjetoLabel,
    selectPinnedBadges,
    splitProjetosLancados,
    type PerfilAba,
    type PerfilProjeto,
    type PerfilPublico
  } from '#lib/perfil.ts';

  type PerfilViewProps = {
    perfil: PerfilPublico;
    aba: PerfilAba;
    basePath: string;
    isSelf: boolean;
    /** E-mail só é fornecido e renderizado no próprio `/perfil`, nunca em `/pessoas/[id]`. */
    email?: string | null;
    /** Listas de Conexões (preenchido no próprio `/perfil`). */
    conexoes?: ConexoesResumo | null;
    /** Publicações sociais do participante (exibidas na aba Atividade). */
    historicoPublicacoes?: SocialHistory | null;
    paginaPublicacoes?: number;
    /** Projetos disponíveis para vincular ao publicar em Atividade. */
    projetos?: ProjetoOption[];
    publicacaoCriada?: boolean;
    rascunhoPublicacao?: { content: string; boardId: string; error: string } | null;
    form?: { message?: string; error?: string } | null;
  };

  let {
    perfil,
    aba,
    basePath,
    isSelf,
    email = null,
    conexoes = null,
    historicoPublicacoes = null,
    paginaPublicacoes = 1,
    projetos = [],
    publicacaoCriada = false,
    rascunhoPublicacao = null,
    form = null
  }: PerfilViewProps = $props();

  let displayName = $derived(perfil.nome.trim() || 'Participante');
  let presenceState = $derived(mapPerfilPresenceState(perfil.presenca));
  let presenceText = $derived(
    perfil.presenca.ativo && perfil.presenca.atividade
      ? perfil.presenca.atividade
      : presenceState === 'focused'
        ? 'Focado'
        : presenceState === 'online'
          ? 'Online'
          : presenceState === 'invisible'
            ? 'Invisível'
            : 'Offline'
  );
  let projetosSplit = $derived(splitProjetosLancados(perfil.projetos));
  let showLancadosSection = $derived(
    perfil.papelConta === 'gerente' || projetosSplit.lancados.length > 0
  );
  let secoesConexoes = $derived(conexoes ? buildConexoesSeccoes(conexoes) : null);
  let totalConexoesListas = $derived(
    secoesConexoes
      ? new Set(secoesConexoes.flatMap((secao) => secao.usuarios.map((u) => u.id))).size
      : 0
  );

  let cosmeticos = $derived(perfil.cosmeticosEquipados);
  let coverClass = $derived(cosmeticoCoverClass(cosmeticos.capa?.tokenKey));
  let frameClass = $derived(cosmeticoFrameClass(cosmeticos.moldura?.tokenKey));
  let titleClass = $derived(cosmeticoTitleClass(cosmeticos.titulo?.tokenKey));
  let effectClass = $derived(cosmeticoEffectClass(cosmeticos.efeito?.tokenKey));
  let badgesDestaque = $derived(
    (perfil.badgesDestaque.length > 0
      ? perfil.badgesDestaque
      : selectPinnedBadges(perfil.badges)
    ).slice(0, 3)
  );
  let tituloPublicacoes = $state<HTMLHeadingElement>();
  let recarregandoPublicacoes = $state(false);

  function abaHref(key: PerfilAba): string {
    return key === 'visao-geral' ? basePath : `${basePath}?aba=${key}`;
  }

  function historicoHref(pagina: number): string {
    const search = pagina > 1 ? `aba=atividade&pagina=${pagina}` : 'aba=atividade';
    return `${basePath}?${search}#sec-publicacoes`;
  }

  async function recarregarPublicacoes(event: SubmitEvent) {
    event.preventDefault();
    if (recarregandoPublicacoes) return;
    recarregandoPublicacoes = true;
    try {
      await invalidate(SOCIAL_HISTORY_DEPENDENCY);
      if (historicoPublicacoes) tituloPublicacoes?.focus();
    } finally {
      recarregandoPublicacoes = false;
    }
  }

  function badgeIconName(icon: string | null): 'award' | 'sparkles' | 'flame' | 'shield' | 'check' {
    if (icon === 'sparkles' || icon === 'flame' || icon === 'shield' || icon === 'check') {
      return icon;
    }
    return 'award';
  }
</script>

{#snippet projetoCard(projeto: PerfilProjeto)}
  <article class="projeto-card">
    <div class="projeto-top">
      <div class="projeto-heading">
        <a href={`/projetos/${projeto.id}`} class="projeto-title">{projeto.title}</a>
        <div class="projeto-chips">
          <Chip tone={estadoProjetoTone(projeto.state)}>{estadoProjetoLabel(projeto.state)}</Chip>
          <Chip tone="neutral">{roleProjetoLabel(projeto.role)}</Chip>
        </div>
      </div>
      {#if projeto.description}
        <p class="projeto-desc">{projeto.description}</p>
      {/if}
    </div>

    <div class="projeto-progress" aria-label={`Progresso de ${projeto.title}: ${projeto.progress}%`}>
      <div class="progress-track">
        <span class="progress-fill" style:width={`${projeto.progress}%`}></span>
      </div>
      <span class="progress-meta tabular-nums">
        {projeto.progress}% ({projeto.doneCount}/{projeto.taskCount})
      </span>
    </div>

    <div class="projeto-footer">
      <a href={`/projetos/${projeto.id}/quadro`} class="projeto-link">
        <Icon name="board" size={14} />
        <span>Quadro</span>
      </a>
      <a href={`/projetos/${projeto.id}/metricas`} class="projeto-link">
        <Icon name="chart" size={14} />
        <span>Métricas</span>
      </a>
    </div>
  </article>
{/snippet}

<article class="perfil-view">
  <div class="perfil-canvas {effectClass}" class:default-canvas={!effectClass}>
  <header class="perfil-hero">
    <div class="perfil-cover {coverClass}" class:cover-default={!coverClass} aria-hidden="true"></div>

    <div class="perfil-identity">
      <div class="perfil-avatar-row">
        <div class="perfil-avatar-ring {frameClass}" class:ring-default={!frameClass}>
          <Avatar name={displayName} size="xl" presence={presenceState} decorative />
        </div>

        <div class="perfil-actions">
          {#if !isSelf}
            <SeguirConexao
              usuarioId={perfil.id}
              seguindo={perfil.vinculo.seguindo}
              nome={displayName}
              size="md"
            />
          {/if}
        </div>
      </div>

      <div class="perfil-meta">
        <div class="perfil-name-row">
          <h1 class="perfil-name">{displayName}</h1>
          {#if titleClass}
            <span class={titleClass}>{cosmeticos.titulo?.nome}</span>
          {/if}
          <Chip tone="brand">{papelContaLabel(perfil.papelConta)}</Chip>
          {#if !isSelf && perfil.vinculo.colegas}
            <Chip tone="social">Colega de Projeto</Chip>
          {/if}
          {#if !isSelf && perfil.vinculo.meSegue}
            <Chip tone="neutral">Segue você</Chip>
          {/if}
        </div>

        <p class="perfil-role-desc">{papelContaDescricao(perfil.papelConta)}</p>

        <div class="perfil-subline">
          <PresenceDot state={presenceState} label={presenceText} />
          {#if isSelf && email}
            <span class="meta-sep" aria-hidden="true">·</span>
            <span class="perfil-email" title="Visível apenas para você">
              <Icon name="inbox" size={13} />
              <span>{email}</span>
            </span>
          {/if}
        </div>

        <nav class="perfil-counters" aria-label="Resumo social">
          <a href={abaHref('conexoes')} class="counter-link">
            <strong class="tabular-nums">{formatNumber(perfil.contadores.seguindo)}</strong>
            <span>seguindo</span>
          </a>
          <a href={abaHref('conexoes')} class="counter-link">
            <strong class="tabular-nums">{formatNumber(perfil.contadores.seguidores)}</strong>
            <span>seguidores</span>
          </a>
          <a href={abaHref('visao-geral')} class="counter-link">
            <strong class="tabular-nums">{formatNumber(perfil.contadores.projetos)}</strong>
            <span>{perfil.contadores.projetos === 1 ? 'projeto' : 'projetos'}</span>
          </a>
        </nav>

        <div class="perfil-quick-links">
          <a href="/badges" class="quick-link">
            <Icon name="award" size={13} />
            <span>Badges</span>
          </a>
          <a href="/loja" class="quick-link">
            <Icon name="store" size={13} />
            <span>Loja de Cosméticos</span>
          </a>
        </div>

        {#if badgesDestaque.length > 0}
          <section class="perfil-destaque" aria-label="Badges em destaque">
            <a href="/badges" class="destaque-head">
              <span>Badges em destaque</span>
              <span class="destaque-count tabular-nums">
                {badgesDestaque.length}/3
                <Icon name="arrow-right" size={12} />
              </span>
            </a>
            <ul class="destaque-list">
              {#each badgesDestaque as badge (badge.id)}
                <li>
                  <a href="/badges" class="destaque-badge" title={`Ver Badges de ${displayName}`}>
                    <span class="destaque-icon" aria-hidden="true">
                      {#if badge.imageUrl}
                        <img src={badge.imageUrl} alt="" width="24" height="24" loading="lazy" />
                      {:else}
                        <Icon name={badgeIconName(badge.icon)} size={15} />
                      {/if}
                    </span>
                    <span class="destaque-name">{badge.name}</span>
                    <Chip tone={raridadeTone(badge.raridade)}>{raridadeLabel(badge.raridade)}</Chip>
                  </a>
                </li>
              {/each}
            </ul>
          </section>
        {/if}
      </div>
    </div>

    <nav class="perfil-tabs" aria-label="Seções do Currículo Vivo">
      {#each PERFIL_ABAS as tab (tab.key)}
        <a
          href={abaHref(tab.key)}
          class="perfil-tab"
          class:active={aba === tab.key}
          aria-current={aba === tab.key ? 'page' : undefined}
        >
          {tab.label}
        </a>
      {/each}
    </nav>
  </header>

  {#if form?.error}
    <p class="feedback error" role="alert">{form.error}</p>
  {:else if form?.message}
    <p class="feedback success" role="status">{form.message}</p>
  {/if}

  <div class="perfil-body">
    {#if aba === 'visao-geral'}
      <section class="stats-strip" aria-label="Resumo de entregas e tempo">
        <div class="stat-block">
          <span class="stat-label">
            <Icon name="circle-check" size={15} />
            <span>Entregas concluídas</span>
          </span>
          <strong class="stat-value tabular-nums">
            {formatNumber(perfil.contadores.entregasConcluidas)}
          </strong>
        </div>

        <div class="stat-block">
          <span class="stat-label">
            <Icon name="clock" size={15} />
            <span>Tempo do Ponto</span>
          </span>
          <strong class="stat-value tabular-nums">
            {formatDuration(perfil.resumoTempo.pontoSeconds)}
          </strong>
        </div>

        <div class="stat-block">
          <span class="stat-label">
            <Icon name="laptop" size={15} />
            <span>Tempo do Companion</span>
          </span>
          <strong class="stat-value tabular-nums">
            {formatDuration(perfil.resumoTempo.companionSeconds)}
          </strong>
        </div>
      </section>

      {#if showLancadosSection}
        <section class="perfil-section" aria-labelledby="sec-projetos-lancados">
          <div class="section-head">
            <h2 id="sec-projetos-lancados" class="section-title">
              <Icon name="sparkles" size={17} />
              <span>Projetos lançados</span>
            </h2>
            <span class="section-count tabular-nums">{projetosSplit.lancados.length}</span>
          </div>

          {#if projetosSplit.lancados.length === 0}
            <p class="empty-state">Nenhum Projeto lançado visível ainda.</p>
          {:else}
            <div class="projetos-grid">
              {#each projetosSplit.lancados as projeto (projeto.id)}
                {@render projetoCard(projeto)}
              {/each}
            </div>
          {/if}
        </section>
      {/if}

      <section class="perfil-section" aria-labelledby="sec-projetos">
        <div class="section-head">
          <h2 id="sec-projetos" class="section-title">
            <Icon name="folder" size={17} />
            <span>{showLancadosSection ? 'Participações em Projetos' : 'Projetos'}</span>
          </h2>
          <span class="section-count tabular-nums">
            {showLancadosSection ? projetosSplit.outros.length : perfil.projetos.length}
          </span>
        </div>

        {#if (showLancadosSection ? projetosSplit.outros : perfil.projetos).length === 0}
          <p class="empty-state">
            {isSelf
              ? 'Você ainda não participa de nenhum Projeto.'
              : 'Nenhum Projeto compartilhado visível.'}
          </p>
        {:else}
          <div class="projetos-grid">
            {#each showLancadosSection ? projetosSplit.outros : perfil.projetos as projeto (projeto.id)}
              {@render projetoCard(projeto)}
            {/each}
          </div>
        {/if}
      </section>

      <section class="perfil-section" aria-labelledby="sec-badges">
        <div class="section-head">
          <h2 id="sec-badges" class="section-title">
            <Icon name="award" size={17} />
            <span>Badges conquistadas</span>
          </h2>
          <span class="section-count tabular-nums">{perfil.badges.length}</span>
        </div>

        {#if perfil.badges.length === 0}
          <p class="empty-state">Nenhuma Badge conquistada ainda.</p>
        {:else}
          <div class="badges-grid">
            {#each perfil.badges as badge (badge.id)}
              <div class="badge-card">
                <div class="badge-icon" aria-hidden="true">
                  {#if badge.imageUrl}
                    <img src={badge.imageUrl} alt="" width="36" height="36" loading="lazy" />
                  {:else}
                    <Icon name={badgeIconName(badge.icon)} size={20} />
                  {/if}
                </div>
                <div class="badge-content">
                  <div class="badge-title-row">
                    <h3 class="badge-name">{badge.name}</h3>
                    <span class="badge-date tabular-nums">{formatDate(badge.awardedAt)}</span>
                  </div>
                  {#if badge.description}
                    <p class="badge-desc">{badge.description}</p>
                  {/if}
                  {#if badge.justification}
                    <p class="badge-justification">{badge.justification}</p>
                  {/if}
                </div>
              </div>
            {/each}
          </div>
        {/if}
      </section>
    {:else if aba === 'atividade'}
      {#if isSelf}
        <section class="perfil-section" aria-labelledby="sec-publicar">
          <div class="section-head">
            <h2 id="sec-publicar" class="section-title">
              <Icon name="send" size={17} />
              <span>Publicar na Atividade</span>
            </h2>
          </div>
          <div class="perfil-composer-shell">
            <PostComposer
              userName={displayName}
              {projetos}
              action="?/publicar&aba=atividade"
              labelledBy="sec-publicar"
              initialDraft={rascunhoPublicacao}
              initialPublished={publicacaoCriada}
            />
          </div>
        </section>
      {/if}

      {#if isSelf}
        <section class="perfil-section" aria-labelledby="sec-publicacoes">
          <div class="section-head">
            <h2 id="sec-publicacoes" class="section-title" tabindex="-1" bind:this={tituloPublicacoes}>
              <Icon name="message" size={17} />
              <span>Publicações</span>
            </h2>
            {#if historicoPublicacoes}
              <span class="section-count tabular-nums">
                {#if historicoPublicacoes.items.length !== historicoPublicacoes.total}
                  {formatNumber(historicoPublicacoes.items.length)} de {formatNumber(historicoPublicacoes.total)}
                {:else}
                  {formatNumber(historicoPublicacoes.total)}
                {/if}
              </span>
            {/if}
          </div>

          {#if !historicoPublicacoes}
            <form
              class="empty-state historico-erro"
              method="get"
              action={`${basePath}#sec-publicacoes`}
              data-sveltekit-reload
              onsubmit={recarregarPublicacoes}
            >
              <input type="hidden" name="aba" value="atividade" />
              {#if paginaPublicacoes > 1}
                <input type="hidden" name="pagina" value={paginaPublicacoes} />
              {/if}
              <p role="status">Não foi possível carregar suas publicações.</p>
              <Button type="submit" variant="outline" class="min-h-11" aria-disabled={recarregandoPublicacoes}>
                {recarregandoPublicacoes ? 'Carregando…' : 'Tentar novamente'}
              </Button>
            </form>
          {:else if historicoPublicacoes.total === 0}
            <p class="empty-state">Você ainda não fez publicações.</p>
          {:else}
            <ul class="atividade-list">
              {#each historicoPublicacoes.items as post (post.id)}
                <li class="atividade-item">
                  <div class="atividade-icon post" aria-hidden="true">
                    <Icon name="message" size={15} />
                  </div>
                  <div class="atividade-content">
                    <p class="publicacao-body">{post.content}</p>
                    <div class="atividade-meta">
                      {#if post.board}
                        <a href={`/projetos/${encodeURIComponent(post.board.id)}`} class="atividade-link">
                          {post.board.title}
                        </a>
                        <span aria-hidden="true">·</span>
                      {/if}
                      <time datetime={post.createdAt} title={formatDate(post.createdAt)}>
                        {formatRelativeTime(post.createdAt)}
                      </time>
                      <span aria-hidden="true">·</span>
                      <span class="tabular-nums">{post.likesCount} curtidas</span>
                      <span aria-hidden="true">·</span>
                      <span class="tabular-nums">{post.commentsCount} comentários</span>
                      <span aria-hidden="true">·</span>
                      <a href={`/?aba=publicacoes#post-${encodeURIComponent(post.id)}`} class="atividade-link">
                        Ver no feed
                        <Icon name="arrow-right" size={12} />
                      </a>
                    </div>
                  </div>
                </li>
              {/each}
            </ul>
            {@const pagina = historicoPublicacoes.page}
            {@const temMais = pagina * SOCIAL_HISTORY_PAGE_SIZE < historicoPublicacoes.total}
            {#if pagina > 1 || temMais}
              <nav class="historico-paginacao" aria-label="Páginas das publicações">
                {#if pagina > 1}
                  <Button variant="outline" class="min-h-11" href={historicoHref(pagina - 1)}>
                    Publicações mais recentes
                  </Button>
                {/if}
                {#if temMais}
                  <Button variant="outline" class="min-h-11" href={historicoHref(pagina + 1)}>
                    Publicações mais antigas
                  </Button>
                {/if}
              </nav>
            {/if}
          {/if}
        </section>
      {/if}

      <section class="perfil-section" aria-labelledby="sec-atividade">
        <div class="section-head">
          <h2 id="sec-atividade" class="section-title">
            <Icon name="flame" size={17} />
            <span>Atividade recente</span>
          </h2>
          <span class="section-count tabular-nums">{perfil.atividadeRecente.length}</span>
        </div>

        {#if perfil.atividadeRecente.length === 0}
          <p class="empty-state">Nenhuma atividade recente nos Projetos visíveis.</p>
        {:else}
          <ul class="atividade-list">
            {#each perfil.atividadeRecente as item (item.id)}
              {@const href = perfilAtividadeHref(item)}
              <li class="atividade-item">
                <div class="atividade-icon {item.source}" aria-hidden="true">
                  {#if item.source === 'ponto'}
                    <Icon name="clock" size={15} />
                  {:else if item.source === 'companion'}
                    <Icon name="laptop" size={15} />
                  {:else}
                    <Icon name="board" size={15} />
                  {/if}
                </div>
                <div class="atividade-content">
                  <div class="atividade-line">
                    <span class="atividade-text">{perfilAtividadeResumo(item)}</span>
                    {#if item.durationSeconds !== null}
                      <Chip tone="neutral" class="tabular-nums">
                        {formatDuration(item.durationSeconds)}
                      </Chip>
                    {/if}
                  </div>
                  <div class="atividade-meta">
                    {#if item.boardTitle}
                      <span class="atividade-board">{item.boardTitle}</span>
                      <span aria-hidden="true">·</span>
                    {/if}
                    <time datetime={item.createdAt} title={formatDate(item.createdAt)}>
                      {formatRelativeTime(item.createdAt)}
                    </time>
                    {#if href}
                      <span aria-hidden="true">·</span>
                      <a {href} class="atividade-link">
                        {item.taskId ? 'Abrir tarefa' : 'Abrir quadro'}
                        <Icon name="arrow-right" size={12} />
                      </a>
                    {/if}
                  </div>
                  {#if item.detail}
                    <p class="atividade-detail">{item.detail}</p>
                  {/if}
                </div>
              </li>
            {/each}
          </ul>
        {/if}
      </section>
    {:else}
      <section class="perfil-section" aria-labelledby="sec-conexoes">
        <div class="section-head">
          <h2 id="sec-conexoes" class="section-title">
            <Icon name="users" size={17} />
            <span>Conexões</span>
          </h2>
        </div>

        {#if isSelf}
          {#if !secoesConexoes}
            <p class="empty-state">Não foi possível carregar suas Conexões agora.</p>
          {:else if totalConexoesListas === 0}
            <p class="empty-state">
              Você ainda não tem Conexões. Participe de um Projeto ou siga colegas para vê-los aqui.
            </p>
          {:else}
            <div class="conexoes-groups">
              {#each secoesConexoes as secao (secao.key)}
                <section class="conexao-group" aria-labelledby={`conexao-group-${secao.key}`}>
                  <h3 id={`conexao-group-${secao.key}`} class="conexao-group-title">
                    {secao.label}
                    <span class="section-count tabular-nums">{secao.usuarios.length}</span>
                  </h3>

                  {#if secao.usuarios.length === 0}
                    <p class="empty-inline">Ninguém aqui ainda.</p>
                  {:else}
                    <ul class="conexoes-list">
                      {#each secao.usuarios as usuario (usuario.id)}
                        <li class="conexao-row">
                          <a href={`/pessoas/${usuario.id}`} class="conexao-person">
                            <Avatar name={usuario.label} size="sm" decorative />
                            <span class="conexao-name">{usuario.label}</span>
                          </a>
                          <div class="conexao-tags">
                            {#if usuario.colega}
                              <Chip tone="social">Colega</Chip>
                            {/if}
                            {#if usuario.meSegue}
                              <Chip tone="neutral">Segue você</Chip>
                            {/if}
                          </div>
                          <SeguirConexao
                            usuarioId={usuario.id}
                            seguindo={usuario.seguindo}
                            nome={usuario.label}
                          />
                        </li>
                      {/each}
                    </ul>
                  {/if}
                </section>
              {/each}
            </div>
          {/if}
        {:else}
          <div class="conexoes-summary">
            <div class="summary-pair">
              <strong class="tabular-nums">{formatNumber(perfil.contadores.seguindo)}</strong>
              <span>seguindo</span>
            </div>
            <div class="summary-pair">
              <strong class="tabular-nums">{formatNumber(perfil.contadores.seguidores)}</strong>
              <span>seguidores</span>
            </div>
            <div class="summary-status">
              {#if perfil.vinculo.colegas}
                <Chip tone="social">Colega de Projeto</Chip>
              {/if}
              {#if perfil.vinculo.meSegue}
                <Chip tone="neutral">Segue você</Chip>
              {/if}
              <SeguirConexao
                usuarioId={perfil.id}
                seguindo={perfil.vinculo.seguindo}
                nome={displayName}
                size="md"
              />
            </div>
          </div>
        {/if}
      </section>
    {/if}
  </div>
  </div>
</article>

<style>
  .perfil-view {
    display: flex;
    flex-direction: column;
    max-width: 88rem;
    width: 100%;
    margin: 0 auto;
    min-height: 100%;
  }

  .perfil-canvas {
    display: flex;
    flex-direction: column;
    flex: 1 1 auto;
    min-height: 100%;
  }

  .perfil-canvas.default-canvas {
    border-inline: 1px solid var(--hairline, var(--border-subtle));
  }

  .perfil-hero {
    border-bottom: 1px solid var(--hairline, var(--border-subtle));
    background: var(--surface-card);
  }

  .perfil-cover {
    height: 10.5rem;
    background-size: cover;
    background-position: center;
  }

  .perfil-cover.cover-default {
    background-image: var(--profile-cover-glow), var(--profile-cover-bg);
  }

  .perfil-identity {
    padding: 0 1.5rem 1.25rem;
  }

  .perfil-avatar-row {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 1rem;
    margin-top: -2.25rem;
    margin-bottom: 0.9rem;
  }

  .perfil-avatar-ring {
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }

  .perfil-avatar-ring.ring-default {
    padding: 0.25rem;
    background: var(--surface-card);
    box-shadow: var(--shadow-sm);
  }

  .perfil-actions {
    padding-bottom: 0.25rem;
  }

  .perfil-meta {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }

  .perfil-name-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.55rem;
  }

  .perfil-name {
    margin: 0;
    color: var(--text-strong);
    font: 800 1.65rem/1.15 var(--app-font-display);
    letter-spacing: -0.03em;
  }

  .perfil-role-desc {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.5;
  }

  .perfil-subline {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin-top: 0.1rem;
  }

  .meta-sep {
    color: var(--text-subtle);
  }

  .perfil-email {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .perfil-counters {
    display: flex;
    flex-wrap: wrap;
    gap: 1.1rem;
    margin-top: 0.55rem;
  }

  .counter-link {
    display: inline-flex;
    align-items: baseline;
    gap: 0.3rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    text-decoration: none;
    border-radius: var(--app-radius-sm);
    transition: color 140ms ease;
  }

  .counter-link strong {
    color: var(--text-strong);
    font-weight: 700;
  }

  .counter-link:hover {
    color: var(--text-strong);
    text-decoration: underline;
  }

  .perfil-quick-links {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    margin-top: 0.45rem;
  }

  .quick-link {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    border: 1px solid var(--border-subtle);
    border-radius: 999px;
    background: var(--surface-soft);
    color: var(--text-muted);
    padding: 0.2rem 0.6rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    text-decoration: none;
    transition:
      color 140ms ease,
      border-color 140ms ease;
  }

  .quick-link:hover {
    color: var(--text-strong);
    border-color: var(--border-strong);
  }

  .perfil-destaque {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    margin-top: 0.65rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-md);
    background: var(--surface-soft);
    padding: 0.65rem 0.75rem;
  }

  .destaque-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    color: var(--text-muted);
    font: 600 var(--text-size-xs) var(--app-font-body);
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .destaque-head:hover {
    color: var(--text-strong);
  }

  .destaque-count {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    color: var(--text-subtle);
  }

  .destaque-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .destaque-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    border: 1px solid var(--border-subtle);
    border-radius: 999px;
    background: var(--surface-card);
    color: var(--text-strong);
    text-decoration: none;
    padding: 0.25rem 0.6rem 0.25rem 0.3rem;
    font: 600 var(--text-size-xs) var(--app-font-body);
    transition:
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .destaque-badge:hover {
    border-color: var(--border-strong);
    background: var(--surface-hover);
  }

  .destaque-icon {
    display: inline-grid;
    place-items: center;
    width: 1.45rem;
    height: 1.45rem;
    border-radius: 50%;
    background: var(--brand-soft);
    color: var(--brand-strong);
    overflow: hidden;
    flex: 0 0 auto;
  }

  .destaque-icon img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .destaque-name {
    max-width: 11rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .counter-link:focus-visible,
  .quick-link:focus-visible,
  .destaque-head:focus-visible,
  .destaque-badge:focus-visible,
  .perfil-tab:focus-visible,
  .projeto-title:focus-visible,
  .projeto-link:focus-visible,
  .atividade-link:focus-visible,
  .conexao-person:focus-visible {
    outline: 2px solid transparent;
    outline-offset: 2px;
    box-shadow: var(--focus-ring);
  }

  .perfil-tabs {
    display: flex;
    align-items: center;
    gap: 0.25rem;
    padding: 0 1.25rem;
    border-top: 1px solid var(--hairline, var(--border-subtle));
    overflow-x: auto;
  }

  .perfil-tab {
    position: relative;
    padding: 0.8rem 0.9rem;
    color: var(--text-muted);
    font: 600 var(--text-size-sm) var(--app-font-body);
    text-decoration: none;
    white-space: nowrap;
    transition: color 140ms ease;
  }

  .perfil-tab:hover {
    color: var(--text-strong);
  }

  .perfil-tab.active {
    color: var(--text-strong);
  }

  .perfil-tab.active::after {
    content: '';
    position: absolute;
    left: 0.65rem;
    right: 0.65rem;
    bottom: 0;
    height: 3px;
    border-radius: 999px 999px 0 0;
    background: var(--brand);
  }

  .feedback {
    margin: 1rem 1.5rem 0;
    border-radius: var(--app-radius-md);
    padding: 0.6rem 0.85rem;
    font-size: var(--text-size-sm);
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

  .perfil-body {
    display: flex;
    flex-direction: column;
    gap: 1.75rem;
    padding: 1.5rem;
  }

  .stats-strip {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 0.85rem;
  }

  .stat-block {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 0.95rem 1.05rem;
  }

  .stat-label {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .stat-value {
    color: var(--text-strong);
    font: 800 1.35rem/1.15 var(--app-font-display);
    letter-spacing: -0.02em;
  }

  .perfil-section {
    display: flex;
    flex-direction: column;
    gap: 0.85rem;
  }

  .section-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.5rem;
    border-bottom: 1px solid var(--hairline, var(--border-subtle));
    padding-bottom: 0.5rem;
  }

  .section-title {
    margin: 0;
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-strong);
    font: 700 1rem/1.3 var(--app-font-display);
    letter-spacing: -0.015em;
  }

  .section-count {
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .projetos-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(19rem, 100%), 1fr));
    gap: 1rem;
  }

  .perfil-composer-shell {
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    overflow: hidden;
    background: var(--surface-card);
  }

  .perfil-composer-shell :global(.composer) {
    border-bottom: 0;
  }

  .publicacao-body {
    margin: 0;
    color: var(--text-strong);
    font-size: var(--text-size-sm);
    line-height: 1.55;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }

  .atividade-icon.post {
    background: var(--social-accent-soft);
    color: var(--social-accent);
  }

  .projeto-card {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.85rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1rem 1.05rem;
    overflow-wrap: anywhere;
    transition: border-color 140ms ease;
  }

  .projeto-card:hover {
    border-color: var(--border-strong);
  }

  .projeto-top {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }

  .projeto-heading {
    display: flex;
    flex-direction: column;
    gap: 0.45rem;
  }

  .projeto-title {
    color: var(--text-strong);
    font: 700 1rem/1.3 var(--app-font-display);
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .projeto-title:hover {
    color: var(--brand-strong);
    text-decoration: underline;
  }

  .projeto-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .projeto-desc {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
    line-height: 1.45;
  }

  .projeto-progress {
    display: flex;
    align-items: center;
    gap: 0.6rem;
  }

  .progress-track {
    flex: 1 1 auto;
    height: 0.4rem;
    border-radius: 999px;
    overflow: hidden;
    background: var(--project-progress-track);
  }

  .progress-fill {
    display: block;
    height: 100%;
    background: var(--project-progress-bar);
  }

  .progress-meta {
    flex: 0 0 auto;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    font-weight: 600;
  }

  .projeto-footer {
    display: flex;
    align-items: center;
    gap: 0.9rem;
    border-top: 1px solid var(--hairline, var(--border-subtle));
    padding-top: 0.65rem;
  }

  .projeto-link {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    font-weight: 600;
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .projeto-link:hover {
    color: var(--text-strong);
  }

  .badges-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(16.5rem, 1fr));
    gap: 0.85rem;
  }

  .badge-card {
    display: flex;
    gap: 0.85rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 0.9rem 1rem;
  }

  .badge-icon {
    width: 2.5rem;
    height: 2.5rem;
    flex: 0 0 auto;
    display: grid;
    place-items: center;
    border-radius: var(--app-radius-md);
    background: var(--brand-soft);
    color: var(--brand-strong);
    overflow: hidden;
  }

  .badge-icon img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  .badge-content {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }

  .badge-title-row {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 0.5rem;
  }

  .badge-name {
    margin: 0;
    color: var(--text-strong);
    font: 700 var(--text-size-sm)/1.3 var(--app-font-display);
  }

  .badge-date {
    flex: 0 0 auto;
    color: var(--text-subtle);
    font-size: var(--text-size-xs);
  }

  .badge-desc,
  .badge-justification {
    margin: 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
    line-height: 1.45;
  }

  .badge-justification {
    color: var(--text-body);
    font-style: italic;
  }

  .atividade-list {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
  }

  .atividade-item {
    display: flex;
    gap: 0.85rem;
    padding: 0.9rem 0.25rem;
    border-bottom: 1px solid var(--hairline, var(--border-subtle));
  }

  .atividade-icon {
    width: 2rem;
    height: 2rem;
    flex: 0 0 auto;
    border-radius: 50%;
    display: grid;
    place-items: center;
    background: var(--surface-soft);
    color: var(--text-muted);
  }

  .atividade-icon.ponto {
    background: var(--state-info-soft);
    color: var(--state-info);
  }

  .atividade-icon.companion {
    background: var(--social-accent-soft);
    color: var(--social-accent);
  }

  .atividade-icon.projeto {
    background: var(--brand-soft);
    color: var(--brand-strong);
  }

  .atividade-content {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }

  .atividade-line {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  .atividade-text {
    color: var(--text-strong);
    font-size: var(--text-size-sm);
    font-weight: 600;
  }

  .atividade-meta {
    display: flex;
    overflow-wrap: anywhere;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .atividade-board {
    font-weight: 600;
  }

  .atividade-link {
    display: inline-flex;
    align-items: center;
    gap: 0.25rem;
    color: var(--social-accent);
    font-weight: 600;
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .atividade-link:hover {
    text-decoration: underline;
  }

  #sec-publicacoes {
    scroll-margin-block-start: 5rem;
  }

  .historico-erro {
    display: flex;
    align-items: flex-start;
    flex-direction: column;
    gap: 0.5rem;
  }

  .historico-erro p {
    margin: 0;
  }

  .historico-paginacao {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
  }

  .atividade-detail {
    margin: 0.15rem 0 0;
    color: var(--text-muted);
    font-size: var(--text-size-xs);
  }

  .conexoes-groups {
    display: flex;
    flex-direction: column;
    gap: 1.35rem;
  }

  .conexao-group {
    display: flex;
    flex-direction: column;
    gap: 0.55rem;
  }

  .conexao-group-title {
    margin: 0;
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    color: var(--text-muted);
    font: 700 var(--text-size-sm)/1.3 var(--app-font-display);
  }

  .conexoes-list {
    margin: 0;
    padding: 0;
    list-style: none;
    display: flex;
    flex-direction: column;
  }

  .conexao-row {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.65rem 0.25rem;
    border-bottom: 1px solid var(--hairline, var(--border-subtle));
  }

  .conexao-person {
    flex: 1 1 auto;
    min-width: 0;
    display: flex;
    align-items: center;
    gap: 0.65rem;
    color: var(--text-strong);
    text-decoration: none;
    border-radius: var(--app-radius-sm);
  }

  .conexao-person:hover .conexao-name {
    color: var(--brand-strong);
    text-decoration: underline;
  }

  .conexao-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-size: var(--text-size-sm);
    font-weight: 600;
  }

  .conexao-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .conexoes-summary {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 1.25rem;
    border: 1px solid var(--border-subtle);
    border-radius: var(--app-radius-lg);
    background: var(--surface-card);
    padding: 1rem 1.2rem;
  }

  .summary-pair {
    display: inline-flex;
    align-items: baseline;
    gap: 0.35rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  .summary-pair strong {
    color: var(--text-strong);
    font-size: 1.15rem;
  }

  .summary-status {
    margin-left: auto;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  .empty-state {
    margin: 0;
    border: 1px dashed var(--border-subtle);
    border-radius: var(--app-radius-lg);
    padding: 1.15rem;
    color: var(--text-muted);
    font-size: var(--text-size-sm);
  }

  .empty-inline {
    margin: 0;
    color: var(--text-subtle);
    font-size: var(--text-size-sm);
  }

  .tabular-nums {
    font-variant-numeric: tabular-nums;
  }

  @media (max-width: 720px) {
    .perfil-canvas.default-canvas {
      border-inline: none;
    }

    .perfil-cover {
      height: 6.5rem;
    }

    .perfil-identity {
      padding: 0 1rem 1rem;
    }

    .perfil-tabs {
      padding: 0 0.75rem;
    }

    .perfil-body {
      padding: 1rem;
    }

    .stats-strip {
      grid-template-columns: 1fr;
    }

    .conexao-tags {
      display: none;
    }

    .summary-status {
      margin-left: 0;
      width: 100%;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .quick-link,
    .destaque-badge,
    .counter-link,
    .projeto-card {
      transition: none;
    }
  }
</style>
