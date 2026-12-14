<script lang="ts">
	import { onMount, tick } from 'svelte';
	import Markdown from '#lib/components/atoms/Markdown/Markdown.svelte';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import TaskActivity from '#lib/components/organisms/TaskActivity/TaskActivity.svelte';
	import TaskConversation from '#lib/components/organisms/TaskConversation/TaskConversation.svelte';
	import {
		PRIORITY_LABELS,
		PRIORITY_OPTIONS,
		parseMovedAt,
		type HomeColumn,
		type HomeMember,
		type TaskArea,
		type TaskTechnology
	} from '#lib/boards.ts';
	import { fetchInterestAreas, searchTechnologies } from '#lib/catalog.ts';
	import { fetchMarkdownPreview } from '#lib/markdown.ts';
	import { authorDisplayName } from '#lib/social.ts';
	import { fetchTaskDetail, updateTask } from '#lib/task-api.ts';
	import {
		formatTaskDate,
		formatTaskDateTime,
		type TaskDetail,
		type TaskMutation
	} from '#lib/task-detail.ts';
	import {
		MAX_TASK_DESCRIPTION,
		MAX_TASK_TECHNOLOGIES,
		MAX_TASK_TITLE,
		TASK_TECHNOLOGIES_LIMIT_MESSAGE,
		selectedTaskTechnologies,
		taskFormFromDetail,
		taskPatchFromForm,
		validateTaskForm,
		type TaskFormErrors,
		type TaskFormValues
	} from '#lib/task-edit.ts';

	let {
		taskId,
		columns,
		members,
		boardMembers,
		canEdit,
		canModerate,
		onClose,
		onSaved
	}: {
		taskId: string;
		columns: HomeColumn[];
		members: HomeMember[];
		boardMembers: HomeMember[];
		canEdit: boolean;
		canModerate: boolean;
		onClose: () => void;
		onSaved: (task: TaskMutation) => void;
	} = $props();

	let dialog = $state<HTMLDialogElement | null>(null);
	let status = $state<'loading' | 'ready' | 'error'>('loading');
	let detail = $state<TaskDetail | null>(null);
	let editing = $state(false);
	let saving = $state(false);
	let formValues = $state<TaskFormValues | null>(null);
	let errors = $state<TaskFormErrors>({});
	let saveError = $state('');
	let saveNotice = $state('');
	let previewHtml = $state<string | null>(null);
	let previewError = $state('');
	let previewTimer: ReturnType<typeof setTimeout> | null = null;
	let previewSequence = 0;
	let areaOptions = $state<TaskArea[]>([]);
	let areasLoading = $state(false);
	let technologyNames = $state<Record<string, string>>({});
	let technologyQuery = $state('');
	let technologyResults = $state<TaskTechnology[]>([]);
	let technologySearching = $state(false);
	let technologySearchError = $state('');
	let technologyOpen = $state(false);
	let technologyActiveIndex = $state(-1);
	let technologySearchTimer: ReturnType<typeof setTimeout> | null = null;
	let technologySearchSequence = 0;

	let assigneeName = $derived(detail?.assignee ? authorDisplayName(detail.assignee) : null);
	let areaSelectOptions = $derived.by(() => {
		const currentArea = detail?.area;
		if (currentArea && !areaOptions.some((area) => area.id === currentArea.id)) {
			return [currentArea, ...areaOptions];
		}
		return areaOptions;
	});
	let availableTechnologies = $derived(
		technologyResults.filter(
			(technology) => !(formValues?.technology_ids ?? []).includes(technology.id)
		)
	);
	let selectedTechnologies = $derived(
		selectedTaskTechnologies(formValues?.technology_ids ?? [], [
			...Object.entries(technologyNames).map(([id, name]) => ({ id, name })),
			...(detail?.technologies ?? [])
		])
	);
	let activeTechnology = $derived(
		technologyOpen && technologyActiveIndex >= 0
			? (availableTechnologies[technologyActiveIndex] ?? null)
			: null
	);

	function showModal(element: HTMLDialogElement) {
		element.showModal();
	}

	async function load() {
		status = 'loading';
		const result = await fetchTaskDetail(taskId);
		detail = result;
		status = result ? 'ready' : 'error';
	}

	function close() {
		dialog?.close();
	}

	function closeFromBackdrop(event: MouseEvent) {
		if (event.target === dialog) close();
	}

	async function renderPreview(text: string) {
		const sequence = ++previewSequence;
		if (!text.trim()) {
			previewHtml = null;
			previewError = '';
			return;
		}

		const result = await fetchMarkdownPreview(text);
		if (sequence !== previewSequence) return;
		if (!result.ok) {
			previewError = result.error;
			return;
		}

		previewError = '';
		previewHtml = result.html;
	}

	function schedulePreview(text: string) {
		if (previewTimer) clearTimeout(previewTimer);
		previewTimer = setTimeout(() => void renderPreview(text), 400);
	}

	async function loadAreas() {
		if (areaOptions.length || areasLoading) return;
		areasLoading = true;
		areaOptions = await fetchInterestAreas();
		areasLoading = false;
	}

	function rememberTechnologies(technologies: readonly TaskTechnology[]) {
		const additions = technologies.filter(
			(technology) => technologyNames[technology.id] !== technology.name
		);
		if (!additions.length) return;
		technologyNames = {
			...technologyNames,
			...Object.fromEntries(additions.map((technology) => [technology.id, technology.name]))
		};
	}

	function resetTechnologySearch() {
		if (technologySearchTimer) clearTimeout(technologySearchTimer);
		technologySearchTimer = null;
		technologySearchSequence += 1;
		technologyQuery = '';
		technologyResults = [];
		technologySearching = false;
		technologySearchError = '';
		technologyOpen = false;
		technologyActiveIndex = -1;
	}

	function startEditing() {
		if (!detail || !canEdit) return;
		formValues = taskFormFromDetail(detail);
		resetTechnologySearch();
		errors = {};
		saveError = '';
		saveNotice = '';
		editing = true;
		void loadAreas();
		void renderPreview(formValues.description);
		void tick().then(() => document.getElementById('task-edit-title')?.focus());
	}

	function cancelEditing() {
		editing = false;
		errors = {};
		saveError = '';
		previewError = '';
		previewHtml = null;
		resetTechnologySearch();
		if (detail) {
			formValues = taskFormFromDetail(detail);
		}
	}

	function clearError(field: keyof TaskFormValues) {
		if (!errors[field]) return;
		const next = { ...errors };
		delete next[field];
		errors = next;
	}

	function addTechnology(technology: TaskTechnology) {
		if (!formValues || formValues.technology_ids.includes(technology.id)) return;
		if (formValues.technology_ids.length >= MAX_TASK_TECHNOLOGIES) {
			errors = { ...errors, technology_ids: TASK_TECHNOLOGIES_LIMIT_MESSAGE };
			return;
		}
		rememberTechnologies([technology]);
		formValues = {
			...formValues,
			technology_ids: [...formValues.technology_ids, technology.id]
		};
		clearError('technology_ids');
		resetTechnologySearch();
		void tick().then(() => document.getElementById('task-edit-technology-search')?.focus());
	}

	function removeTechnology(technologyId: string) {
		if (!formValues) return;
		formValues = {
			...formValues,
			technology_ids: formValues.technology_ids.filter((id) => id !== technologyId)
		};
		clearError('technology_ids');
	}

	async function runTechnologySearch(query: string) {
		const sequence = ++technologySearchSequence;
		const results = await searchTechnologies(query);
		if (sequence !== technologySearchSequence) return;
		technologySearching = false;
		technologyResults = results;
		rememberTechnologies(results);
		technologyActiveIndex = results.length ? 0 : -1;
		technologySearchError = results.length
			? ''
			: 'Nenhuma tecnologia aprovada encontrada para essa busca.';
	}

	function scheduleTechnologySearch() {
		if (technologySearchTimer) clearTimeout(technologySearchTimer);
		const query = technologyQuery.trim();
		technologySearchSequence += 1;
		if (!query) {
			technologyResults = [];
			technologySearching = false;
			technologySearchError = '';
			technologyOpen = false;
			technologyActiveIndex = -1;
			return;
		}
		technologySearching = true;
		technologySearchError = '';
		technologyOpen = true;
		const sequence = technologySearchSequence;
		technologySearchTimer = setTimeout(() => {
			if (sequence === technologySearchSequence) void runTechnologySearch(query);
		}, 250);
	}

	function onTechnologyInput(event: Event) {
		technologyQuery = (event.currentTarget as HTMLInputElement).value;
		scheduleTechnologySearch();
	}

	function onTechnologyKeydown(event: KeyboardEvent) {
		if (event.key === 'ArrowDown') {
			event.preventDefault();
			if (!technologyQuery.trim()) return;
			if (!technologyOpen) {
				technologyOpen = true;
				technologyActiveIndex = availableTechnologies.length ? 0 : -1;
				return;
			}
			if (availableTechnologies.length) {
				technologyActiveIndex = (technologyActiveIndex + 1) % availableTechnologies.length;
			}
		} else if (event.key === 'ArrowUp') {
			if (technologyOpen && availableTechnologies.length) {
				event.preventDefault();
				technologyActiveIndex =
					(technologyActiveIndex - 1 + availableTechnologies.length) %
					availableTechnologies.length;
			}
		} else if (event.key === 'Enter') {
			if (technologyOpen && activeTechnology) {
				event.preventDefault();
				addTechnology(activeTechnology);
			}
		} else if (event.key === 'Escape' && technologyOpen) {
			event.preventDefault();
			technologyOpen = false;
		}
	}

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		if (!detail || !formValues || saving) return;

		const found = validateTaskForm(formValues);
		errors = found;
		const fields = Object.keys(found) as (keyof TaskFormValues)[];
		if (fields.length) {
			const first = fields[0];
			const focusId =
				first === 'technology_ids' ? 'task-edit-technology-search' : `task-edit-${first}`;
			document.getElementById(focusId)?.focus();
			return;
		}

		saving = true;
		saveError = '';
		const result = await updateTask(detail.id, taskPatchFromForm(formValues));
		if (!result.ok) {
			saving = false;
			saveError = result.error;
			return;
		}

		const task = result.task;
		const column = columns.find((item) => item.id === task.column_id);
		const member = task.assignee_id
			? members.find((item) => item.user_id === task.assignee_id)
			: undefined;

		const updated: TaskDetail = {
			...detail,
			title: task.title,
			description: task.description,
			column: column
				? { id: column.id, name: column.name, status: column.status }
				: detail.column,
			assignee: task.assignee_id
				? member
					? { id: member.user_id, nome: member.nome, email: member.email, imagem: member.imagem }
					: detail.assignee
				: null,
			priority: task.priority,
			due_date: task.due_date,
			position: task.position,
			completed_at: task.completed_at,
			moved_at: parseMovedAt(task.moved_at),
			updated_at: task.updated_at,
			area: task.area,
			technologies: task.technologies
		};
		// O HTML da descrição é gerado na leitura: relê para não mostrar markdown antigo.
		detail = (await fetchTaskDetail(task.id)) ?? { ...updated, description_html: null };
		saving = false;
		formValues = taskFormFromDetail(detail);
		resetTechnologySearch();
		editing = false;
		saveNotice = 'Alterações salvas.';
		onSaved(task);
	}

	onMount(() => {
		void load();
		return () => {
			if (previewTimer) clearTimeout(previewTimer);
			if (technologySearchTimer) clearTimeout(technologySearchTimer);
		};
	});
</script>

<dialog
	bind:this={dialog}
	use:showModal
	class="task-drawer"
	aria-labelledby={editing ? 'task-drawer-edit-heading' : 'task-drawer-heading'}
	aria-busy={status === 'loading' || saving}
	onclick={closeFromBackdrop}
	onclose={onClose}
>
	<div class="drawer-surface status-{detail?.column.status ?? 'unknown'}">
		<header class="drawer-bar">
			{#if status === 'ready' && detail}
				{#if editing}
					<div class="bar-actions">
						<button
							type="button"
							class="bar-button ghost"
							onclick={cancelEditing}
							disabled={saving}
						>
							Cancelar
						</button>
						<button
							type="submit"
							form="task-edit-form"
							class="bar-button primary"
							disabled={saving}
						>
							{saving ? 'Salvando…' : 'Salvar alterações'}
						</button>
					</div>
				{:else if canEdit}
					<button type="button" class="bar-button ghost edit" onclick={startEditing}>
						Editar
					</button>
				{:else}
					<span class="readonly-chip">Somente leitura</span>
				{/if}
			{/if}
			<button
				type="button"
				class="drawer-close"
				aria-label="Fechar detalhe da tarefa"
				onclick={close}
			>
				×
			</button>
		</header>

		<div class="drawer-content">
			{#if status === 'loading'}
				<h2 id="task-drawer-heading">Detalhe da tarefa</h2>
				<div class="drawer-loading" aria-hidden="true">
					<span class="skeleton short"></span>
					<span class="skeleton"></span>
					<span class="skeleton"></span>
					<span class="skeleton medium"></span>
				</div>
				<p class="drawer-status" role="status">Carregando o detalhe da tarefa…</p>
			{:else if status === 'error'}
				<h2 id="task-drawer-heading">Detalhe da tarefa</h2>
				<div class="drawer-error" role="alert">
					<p>
						Não foi possível carregar o detalhe desta tarefa. A tarefa pode ter sido removida ou o
						acesso ao quadro mudou.
					</p>
					<button type="button" onclick={load}>Tentar novamente</button>
				</div>
			{:else if detail}
				{#if editing && formValues}
					<h2 id="task-drawer-edit-heading" class="edit-heading">Editar tarefa</h2>
					<p class="edit-subtitle">As mudanças aparecem no cartão assim que você salvar.</p>

					<form id="task-edit-form" class="task-edit-form" onsubmit={submit} novalidate>
						{#if saveError}
							<p class="save-error" role="alert">{saveError}</p>
						{/if}

						<div class="edit-field title-field">
							<label for="task-edit-title">Título</label>
							<input
								id="task-edit-title"
								bind:value={formValues.title}
								maxlength={MAX_TASK_TITLE}
								autocomplete="off"
								aria-invalid={errors.title ? 'true' : undefined}
								aria-describedby={errors.title ? 'task-edit-title-error' : undefined}
								oninput={() => clearError('title')}
							/>
							{#if errors.title}
								<p id="task-edit-title-error" class="field-error">{errors.title}</p>
							{/if}
						</div>

						<div class="edit-field">
							<label for="task-edit-description">Descrição</label>
							<textarea
								id="task-edit-description"
								bind:value={formValues.description}
								rows="5"
								maxlength={MAX_TASK_DESCRIPTION}
								placeholder="Contexto, critérios e combinados da tarefa"
								aria-invalid={errors.description ? 'true' : undefined}
								aria-describedby={errors.description
									? 'task-edit-description-error'
									: 'task-edit-description-hint'}
								oninput={() => {
									clearError('description');
									if (formValues) schedulePreview(formValues.description);
								}}
							></textarea>
							<div class="field-hint" id="task-edit-description-hint">
								<span>Markdown: negrito, itálico, listas, código, links e citações.</span>
								<span class="counter">
									{formValues.description.length}/{MAX_TASK_DESCRIPTION}
								</span>
							</div>
							{#if errors.description}
								<p id="task-edit-description-error" class="field-error">{errors.description}</p>
							{/if}
							<section class="edit-preview" aria-labelledby="task-edit-preview-heading">
								<h3 id="task-edit-preview-heading" class="preview-heading">Prévia</h3>
								{#if previewError}
									<p class="field-error" role="alert">{previewError}</p>
								{:else if previewHtml}
									<Markdown html={previewHtml} />
								{:else}
									<p class="preview-empty">A prévia aparece enquanto você escreve.</p>
								{/if}
							</section>
						</div>

						<div class="edit-meta">
							<div class="edit-field">
								<label for="task-edit-assignee">Responsável</label>
								<select id="task-edit-assignee" bind:value={formValues.assignee_id}>
									<option value="">Sem responsável</option>
									{#each members as member (member.user_id)}
										<option value={member.user_id}>{authorDisplayName(member)}</option>
									{/each}
								</select>
							</div>

							<div class="edit-field">
								<label for="task-edit-area_id">Área</label>
								<select
									id="task-edit-area_id"
									bind:value={formValues.area_id}
									aria-describedby={areasLoading ? 'task-edit-area_id-hint' : undefined}
								>
									<option value="">Sem área</option>
									{#each areaSelectOptions as area (area.id)}
										<option value={area.id}>{area.name}</option>
									{/each}
								</select>
								{#if areasLoading}
									<span class="field-hint" id="task-edit-area_id-hint">Carregando áreas…</span>
								{/if}
							</div>

							<div class="edit-field">
								<label for="task-edit-priority">Prioridade</label>
								<select id="task-edit-priority" bind:value={formValues.priority}>
									{#each PRIORITY_OPTIONS as option (option.value)}
										<option value={option.value}>{option.label}</option>
									{/each}
								</select>
							</div>

							<div class="edit-field">
								<label for="task-edit-due_date">Prazo</label>
								<input
									id="task-edit-due_date"
									type="date"
									bind:value={formValues.due_date}
									aria-invalid={errors.due_date ? 'true' : undefined}
									aria-describedby={errors.due_date ? 'task-edit-due_date-error' : undefined}
									oninput={() => clearError('due_date')}
								/>
								{#if errors.due_date}
									<p id="task-edit-due_date-error" class="field-error">{errors.due_date}</p>
								{/if}
							</div>

							<div class="edit-field">
								<label for="task-edit-column_id">Coluna</label>
								<select
									id="task-edit-column_id"
									bind:value={formValues.column_id}
									aria-invalid={errors.column_id ? 'true' : undefined}
									aria-describedby={errors.column_id
										? 'task-edit-column_id-error'
										: undefined}
									onchange={() => clearError('column_id')}
								>
									{#each columns as column (column.id)}
										<option value={column.id}>{column.name}</option>
									{/each}
								</select>
								{#if errors.column_id}
									<p id="task-edit-column_id-error" class="field-error">{errors.column_id}</p>
								{/if}
							</div>
						</div>

						<div class="edit-field technology-field">
							<label for="task-edit-technology-search">Tecnologias</label>
							<p class="field-hint" id="task-edit-technology_ids-hint">
								Escolha até {MAX_TASK_TECHNOLOGIES} tecnologias aprovadas. Digite para buscar, use as
								setas para navegar e Enter para adicionar.
							</p>
							{#if selectedTechnologies.length}
								<ul class="technology-selected" aria-label="Tecnologias selecionadas">
									{#each selectedTechnologies as technology (technology.id)}
										<li>
											<span>{technology.name}</span>
											<button
												type="button"
												class="technology-remove"
												aria-label={`Remover ${technology.name}`}
												onclick={() => removeTechnology(technology.id)}
											>
												×
											</button>
										</li>
									{/each}
								</ul>
							{/if}
							<div class="technology-search">
								<input
									id="task-edit-technology-search"
									type="text"
									role="combobox"
									aria-expanded={technologyOpen}
									aria-controls={technologyOpen ? 'task-edit-technology-listbox' : undefined}
									aria-autocomplete="list"
									aria-activedescendant={activeTechnology
										? `technology-option-${activeTechnology.id}`
										: undefined}
									aria-describedby="task-edit-technology_ids-hint"
									aria-invalid={errors.technology_ids ? 'true' : undefined}
									placeholder={
										formValues.technology_ids.length >= MAX_TASK_TECHNOLOGIES
											? `Limite de ${MAX_TASK_TECHNOLOGIES} tecnologias atingido`
											: 'Buscar tecnologia…'
									}
									autocomplete="off"
									value={technologyQuery}
									disabled={formValues.technology_ids.length >= MAX_TASK_TECHNOLOGIES}
									oninput={onTechnologyInput}
									onkeydown={onTechnologyKeydown}
									onfocus={() => {
										if (technologyQuery.trim()) technologyOpen = true;
									}}
									onblur={() => {
										setTimeout(() => {
											technologyOpen = false;
										}, 150);
									}}
								/>
								{#if technologyOpen}
									<div class="technology-results">
										{#if technologySearching}
											<p class="technology-status" role="status">Buscando tecnologias…</p>
										{/if}
										<ul
											id="task-edit-technology-listbox"
											role="listbox"
											aria-label="Tecnologias encontradas"
										>
											{#if !technologySearching}
												{#each availableTechnologies as technology, index (technology.id)}
													<!-- svelte-ignore a11y_click_events_have_key_events -->
													<li
														id={`technology-option-${technology.id}`}
														role="option"
														aria-selected={index === technologyActiveIndex}
														class:active={index === technologyActiveIndex}
														onmousedown={(event) => event.preventDefault()}
														onclick={() => addTechnology(technology)}
														onmouseenter={() => technologyActiveIndex = index}
													>
														{technology.name}
													</li>
												{/each}
											{/if}
										</ul>
										{#if !technologySearching && technologySearchError}
											<p class="technology-status" role="status">{technologySearchError}</p>
										{/if}
										{#if !technologySearching && !availableTechnologies.length && !technologySearchError}
											<p class="technology-status" role="status">
												Nenhuma tecnologia disponível para adicionar.
											</p>
										{/if}
									</div>
								{/if}
							</div>
							{#if errors.technology_ids}
								<p id="task-edit-technology_ids-error" class="field-error">
									{errors.technology_ids}
								</p>
							{/if}
						</div>
					</form>
				{:else}
					<h2 id="task-drawer-heading">{detail.title}</h2>

					{#if saveNotice}
						<p class="save-notice" role="status">{saveNotice}</p>
					{/if}

					<p class="column-chip {detail.column.status}">
						<span class="sr-only">Coluna:</span>
						<i aria-hidden="true"></i>{detail.column.name}
					</p>

					{#if detail.description_html}
						<div class="drawer-description">
							<Markdown html={detail.description_html} />
						</div>
					{:else if detail.description}
						<p class="drawer-description plain">{detail.description}</p>
					{:else}
						<p class="drawer-description empty">Esta tarefa ainda não tem descrição.</p>
					{/if}
					<dl class="drawer-fields">
						<div>
							<dt>Responsável</dt>
							<dd>
								{#if assigneeName}
									<span class="assignee">
										<span class="assignee-foto" aria-hidden="true">
											<ImagemDePerfil
												nome={detail.assignee?.nome ?? ''}
												email={detail.assignee?.email ?? ''}
												imagem={detail.assignee?.imagem ?? null}
												tamanho={128}
												classe="h-full w-full"
											/>
										</span>
										{assigneeName}
									</span>
								{:else}
									<span class="unset">Sem responsável</span>
								{/if}
							</dd>
						</div>
						<div>
							<dt>Área</dt>
							<dd>
								{#if detail.area}
									<span class="area-value">{detail.area.name}</span>
								{:else}
									<span class="unset">Sem área</span>
								{/if}
							</dd>
						</div>
						<div class="drawer-field-wide">
							<dt>Tecnologias</dt>
							<dd>
								{#if detail.technologies.length}
									<ul class="drawer-technologies" aria-label="Tecnologias da tarefa">
										{#each detail.technologies as technology (technology.id)}
											<li>{technology.name}</li>
										{/each}
									</ul>
								{:else}
									<span class="unset">Sem tecnologias</span>
								{/if}
							</dd>
						</div>
						<div>
							<dt>Prioridade</dt>
							<dd>
								<span class="priority {detail.priority}">
									⚑ {PRIORITY_LABELS[detail.priority]}
								</span>
							</dd>
						</div>
						<div>
							<dt>Prazo</dt>
							<dd>
								{formatTaskDate(detail.due_date) ?? 'Sem prazo'}
							</dd>
						</div>
						<div>
							<dt>Conclusão</dt>
							<dd>
								{formatTaskDateTime(detail.completed_at) ?? 'Em aberto'}
							</dd>
						</div>
					</dl>

					<footer class="drawer-dates">
						<span>Criada em {formatTaskDate(detail.created_at) ?? 'data desconhecida'}</span>
						<span>Atualizada em {formatTaskDate(detail.updated_at) ?? 'data desconhecida'}</span>
						<span>
							Última movimentação em {formatTaskDate(detail.moved_at) ?? 'data desconhecida'}
						</span>
					</footer>

					<TaskConversation
						taskId={detail.id}
						canWrite={canEdit}
						{canModerate}
						{boardMembers}
					/>
					<TaskActivity taskId={detail.id} />
				{/if}
			{/if}
		</div>
	</div>
</dialog>

<style>
	.task-drawer {
		position: fixed;
		z-index: 30;
		inset: 0 0 0 auto;
		width: min(34rem, 100vw);
		max-width: 100vw;
		height: 100dvh;
		max-height: 100dvh;
		margin: 0;
		padding: 0;
		border: 0;
		overflow: hidden;
		background: var(--card);
		color: var(--foreground);
		color-scheme: dark;
		box-shadow: -30px 0 70px rgba(0, 0, 0, 0.45);
		animation: drawer-in 0.22s ease-out;
	}

	:global(html[data-tema='light']) .task-drawer {
		color-scheme: light;
	}

	.task-drawer::backdrop {
		background: rgba(2, 3, 11, 0.62);
		backdrop-filter: blur(2px);
	}

	.drawer-surface {
		display: flex;
		height: 100%;
		box-sizing: border-box;
		flex-direction: column;
		overflow-y: auto;
		border-left: 3px solid var(--border-strong);
		background: var(--card);
	}

	.drawer-surface.status-backlog {
		border-left-color: var(--muted-foreground);
	}

	.drawer-surface.status-refinement {
		border-left-color: var(--cyan);
	}

	.drawer-surface.status-todo {
		border-left-color: var(--blue);
	}

	.drawer-surface.status-in_progress {
		border-left-color: var(--primary);
	}

	.drawer-surface.status-ready_for_testing {
		border-left-color: var(--yellow);
	}

	.drawer-surface.status-testing {
		border-left-color: var(--accent);
	}

	.drawer-surface.status-done {
		border-left-color: var(--green);
	}

	.drawer-bar {
		position: sticky;
		top: 0;
		z-index: 1;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.6rem;
		padding: 0.9rem 1.1rem 0.4rem;
		background: var(--card);
	}

	.bar-actions {
		display: flex;
		align-items: center;
		gap: 0.5rem;
	}

	.bar-button {
		border: 1px solid transparent;
		border-radius: 2rem;
		padding: 0.38rem 0.9rem;
		cursor: pointer;
		font: 700 0.78rem var(--app-font-display);
		transition: background 0.15s, border-color 0.15s, color 0.15s;
	}

	.bar-button.ghost {
		border-color: var(--border-strong);
		background: transparent;
		color: var(--primary-text);
	}

	.bar-button.ghost:hover {
		background: var(--surface-soft);
	}

	.bar-button.primary {
		background: var(--primary);
		color: var(--primary-foreground);
	}

	.bar-button.primary:hover {
		background: color-mix(in srgb, var(--primary) 86%, white);
	}

	.bar-button:disabled {
		cursor: progress;
		opacity: 0.65;
	}

	.bar-button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.readonly-chip {
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.2rem 0.6rem;
		color: var(--muted-foreground);
		font: 600 0.7rem var(--app-font-display);
	}

	.drawer-close {
		display: grid;
		width: 2.1rem;
		height: 2.1rem;
		place-items: center;
		border: 0;
		border-radius: 50%;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 1.5rem;
		line-height: 1;
	}

	.drawer-close:hover {
		background: var(--surface-soft);
		color: var(--foreground);
	}

	.drawer-close:focus-visible,
	.drawer-error button:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.drawer-content {
		padding: 0 2rem 2.25rem;
	}

	.drawer-content h2 {
		margin: 0.55rem 0 0;
		color: var(--foreground);
		font: 700 clamp(1.3rem, 2vw, 1.5rem) var(--app-font-display);
		letter-spacing: -0.035em;
		line-height: 1.22;
		overflow-wrap: anywhere;
	}

	.edit-heading {
		margin-top: 0.2rem;
		font-size: 1.12rem;
		letter-spacing: -0.02em;
	}

	.edit-subtitle {
		margin: 0.35rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.column-chip {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		margin: 0;
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.25rem 0.65rem 0.25rem 0.55rem;
		background: var(--surface-soft);
		font: 600 0.72rem var(--app-font-display);
	}

	.column-chip i {
		width: 0.5rem;
		height: 0.5rem;
		border-radius: 50%;
		background: currentColor;
	}

	.column-chip.backlog {
		color: var(--muted-foreground);
	}

	.column-chip.refinement {
		color: var(--cyan);
	}

	.column-chip.todo {
		color: var(--blue);
	}

	.column-chip.in_progress {
		color: var(--primary-text);
	}

	.column-chip.ready_for_testing {
		color: var(--yellow);
	}

	.column-chip.testing {
		color: var(--accent);
	}

	.column-chip.done {
		color: var(--green);
	}

	.drawer-description {
		margin: 1.1rem 0 0;
		color: var(--foreground);
		font: 400 0.9rem/1.65 var(--app-font-body);
		overflow-wrap: anywhere;
	}

	.drawer-description.plain {
		white-space: pre-wrap;
	}

	.drawer-description.empty {
		color: var(--muted-foreground);
	}

	.edit-preview {
		display: grid;
		gap: 0.45rem;
		margin-top: 0.5rem;
		border-left: 3px solid var(--border-strong);
		padding: 0.15rem 0 0.15rem 0.9rem;
	}

	.preview-heading {
		margin: 0;
		color: var(--muted-foreground);
		font: 600 0.78rem var(--app-font-body);
		letter-spacing: 0;
		text-transform: none;
	}

	.preview-empty {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.drawer-fields .drawer-field-wide {
		grid-column: 1 / -1;
	}

	.area-value {
		font-weight: 700;
	}

	.drawer-technologies {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.drawer-technologies li {
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.15rem 0.55rem;
		background: var(--surface-soft);
		color: var(--primary-text);
		font: 600 0.72rem var(--app-font-display);
	}

	.technology-field {
		padding-top: 1.15rem;
		border-top: 1px solid var(--border);
	}

	.technology-selected {
		display: flex;
		flex-wrap: wrap;
		gap: 0.4rem;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.technology-selected li {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
		border: 1px solid var(--border);
		border-radius: 2rem;
		padding: 0.18rem 0.3rem 0.18rem 0.6rem;
		background: var(--surface-soft);
		color: var(--primary-text);
		font: 600 0.76rem var(--app-font-display);
	}

	.technology-remove {
		display: grid;
		width: 1.25rem;
		height: 1.25rem;
		place-items: center;
		border: 0;
		border-radius: 50%;
		padding: 0;
		background: transparent;
		color: var(--muted-foreground);
		cursor: pointer;
		font-size: 0.95rem;
		line-height: 1;
	}

	.technology-remove:hover {
		background: color-mix(in srgb, var(--destructive) 18%, transparent);
		color: var(--destructive);
	}

	.technology-remove:focus-visible {
		outline: 2px solid var(--primary);
		outline-offset: 1px;
	}

	.technology-search {
		position: relative;
	}

	.technology-results {
		position: absolute;
		z-index: 2;
		top: calc(100% + 0.3rem);
		right: 0;
		left: 0;
		max-height: 14rem;
		overflow-y: auto;
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		background: var(--card);
		box-shadow: 0 16px 32px rgba(0, 0, 0, 0.28);
	}

	.technology-results ul {
		margin: 0;
		padding: 0.25rem;
		list-style: none;
	}

	.technology-results li {
		display: block;
		width: 100%;
		box-sizing: border-box;
		border-radius: 0.55rem;
		padding: 0.5rem 0.65rem;
		color: var(--foreground);
		cursor: pointer;
		font: 500 0.83rem var(--app-font-display);
		text-align: left;
	}

	.technology-results li:hover,
	.technology-results li.active {
		background: var(--surface-soft);
		color: var(--primary-text);
	}

	.technology-status {
		margin: 0;
		padding: 0.6rem 0.7rem;
		color: var(--muted-foreground);
		font-size: 0.78rem;
	}

	.drawer-fields {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 1.15rem 1.4rem;
		margin: 1.6rem 0 0;
		padding: 1.35rem 0 0;
		border-top: 1px solid var(--border);
	}

	.drawer-fields dt {
		color: var(--muted-foreground);
		font: 600 0.72rem var(--app-font-display);
	}

	.drawer-fields dd {
		margin: 0.3rem 0 0;
		color: var(--foreground);
		font-size: 0.85rem;
	}

	.assignee {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
	}

	.assignee-foto {
		display: grid;
		width: 1.75rem;
		height: 1.75rem;
		flex: 0 0 auto;
		place-items: center;
		overflow: hidden;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.72rem var(--app-font-display);
	}

	.unset {
		color: var(--muted-foreground);
	}

	.priority {
		font-weight: 700;
	}

	.priority.low {
		color: var(--green);
	}

	.priority.medium {
		color: var(--yellow);
	}

	.priority.high {
		color: var(--destructive);
	}

	.priority.urgent {
		color: var(--primary-text);
	}

	.save-notice {
		display: inline-flex;
		align-items: center;
		gap: 0.4rem;
		margin: 0.7rem 0 0;
		color: var(--green);
		font: 600 0.78rem var(--app-font-display);
	}

	.task-edit-form {
		display: grid;
		gap: 1.15rem;
		margin: 1.25rem 0 0;
	}

	.edit-field {
		display: grid;
		gap: 0.35rem;
		min-width: 0;
	}

	.edit-field label {
		color: var(--muted-foreground);
		font: 600 0.74rem var(--app-font-display);
	}

	.edit-field input,
	.edit-field textarea,
	.edit-field select {
		width: 100%;
		box-sizing: border-box;
		border: 1px solid var(--border);
		border-radius: 0.8rem;
		padding: 0.58rem 0.75rem;
		background: var(--surface-soft);
		color: var(--foreground);
		font: 500 0.88rem var(--app-font-display);
		outline: none;
		transition: border-color 0.15s, box-shadow 0.15s;
	}

	.edit-field textarea {
		min-height: 8.5rem;
		line-height: 1.6;
		resize: vertical;
	}

	.edit-field.title-field input {
		padding: 0.6rem 0.8rem;
		background: var(--card);
		font: 700 1.15rem var(--app-font-display);
		letter-spacing: -0.02em;
	}

	.edit-field input:focus-visible,
	.edit-field textarea:focus-visible,
	.edit-field select:focus-visible {
		border-color: var(--primary);
		box-shadow: 0 0 0 3px rgba(120, 89, 255, 0.25);
	}

	.edit-field [aria-invalid='true'] {
		border-color: var(--destructive);
	}

	.edit-meta {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 1rem 1.1rem;
		padding-top: 1.15rem;
		border-top: 1px solid var(--border);
	}

	.field-hint {
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		color: var(--muted-foreground);
		font-size: 0.7rem;
	}

	.field-hint .counter {
		font-variant-numeric: tabular-nums;
	}

	.field-error {
		margin: 0;
		color: var(--destructive);
		font-size: 0.74rem;
	}

	.save-error {
		margin: 0;
		border: 1px solid color-mix(in srgb, var(--destructive) 40%, transparent);
		border-radius: 0.7rem;
		padding: 0.65rem 0.8rem;
		background: color-mix(in srgb, var(--destructive) 12%, transparent);
		color: var(--destructive);
		font-size: 0.8rem;
	}

	.drawer-dates {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem 1.1rem;
		margin-top: 1.6rem;
		padding-top: 1rem;
		border-top: 1px solid var(--surface-soft);
		color: var(--muted-foreground);
		font-size: 0.72rem;
	}

	.drawer-loading {
		display: grid;
		gap: 0.7rem;
		margin-top: 1.4rem;
	}

	.skeleton {
		display: block;
		width: 100%;
		height: 0.8rem;
		border-radius: 0.4rem;
		background: var(--surface-soft);
		animation: skeleton-pulse 1.4s ease-in-out infinite;
	}

	.skeleton.short {
		width: 35%;
	}

	.skeleton.medium {
		width: 65%;
	}

	.drawer-status {
		margin: 1rem 0 0;
		color: var(--muted-foreground);
		font-size: 0.82rem;
	}

	.drawer-error {
		display: grid;
		gap: 0.9rem;
		margin-top: 1.4rem;
		justify-items: start;
	}

	.drawer-error p {
		margin: 0;
		color: var(--muted-foreground);
		font-size: 0.88rem;
	}

	.drawer-error button {
		border: 1px solid var(--border-strong);
		border-radius: 0.8rem;
		padding: 0.55rem 0.95rem;
		background: var(--surface-soft);
		color: var(--foreground);
		cursor: pointer;
		font: 700 0.8rem var(--app-font-display);
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	@keyframes drawer-in {
		from {
			transform: translateX(2.5rem);
			opacity: 0;
		}
		to {
			transform: none;
			opacity: 1;
		}
	}

	@keyframes skeleton-pulse {
		50% {
				opacity: 0.45;
			}
	}

	@media (prefers-reduced-motion: reduce) {
		.task-drawer,
		.skeleton {
			animation: none;
		}
	}

	@media (max-width: 780px) {
		.task-drawer {
			inset: 0;
			width: 100vw;
		}

		.drawer-bar {
			padding: 0.7rem 0.85rem 0.35rem;
		}

		.drawer-content {
			padding: 0 1.25rem 1.75rem;
		}

		.drawer-fields {
			gap: 1rem;
		}
	}

	@media (max-width: 540px) {
		.edit-meta {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
