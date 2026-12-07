<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { authorInitial, MAX_POST_CONTENT, postContentError } from '#lib/social.ts';

	type ProjectOption = { id: string; title: string };
	type ComposerUser = { id: string; nome: string; email: string };

	let {
		user,
		projects,
		onPublished
	}: {
		user: ComposerUser;
		projects: ProjectOption[];
		onPublished: () => void;
	} = $props();

	let draft = $state('');
	let draftProject = $state('');
	let submitting = $state(false);
	let error = $state('');

	const authorName = $derived(user.nome.trim() || user.email || 'Você');
	const draftError = $derived(postContentError(draft));
	const overLimit = $derived(draft.trim().length > MAX_POST_CONTENT);

	const submit: SubmitFunction = () => {
		submitting = true;
		error = '';
		return async ({ result, update }) => {
			submitting = false;
			if (result.type === 'success') {
				draft = '';
				draftProject = '';
				onPublished();
				await update();
				return;
			}
			if (result.type === 'failure') {
				const payload = (result.data ?? {}) as { error?: unknown };
				error =
					typeof payload.error === 'string'
						? payload.error
						: 'Não foi possível publicar agora. Tente novamente.';
				return;
			}
			await update();
		};
	};
</script>

<section class="composer" aria-label="Nova publicação">
	<header class="composer-head">
		<span class="avatar" aria-hidden="true">{authorInitial(user)}</span>
		<div class="identity">
			<strong>{authorName}</strong>
			<span>Compartilhe com a comunidade</span>
		</div>
	</header>

	<form method="POST" action="?/create" use:enhance={submit} class="composer-form">
		<label class="sr-only" for="post-content">No que você está trabalhando hoje?</label>
		<textarea
			id="post-content"
			name="content"
			bind:value={draft}
			rows="3"
			maxlength={MAX_POST_CONTENT}
			placeholder="No que você está trabalhando hoje?"
			required
		></textarea>

		<div class="composer-actions">
			<label class="project-field">
				<span class="sr-only">Projeto (opcional)</span>
				<select name="project_id" bind:value={draftProject}>
					<option value="">Sem projeto</option>
					{#each projects as project (project.id)}
						<option value={project.id}>{project.title}</option>
					{/each}
				</select>
			</label>

			<span class="counter" class:over-limit={overLimit}>
				{draft.trim().length}/{MAX_POST_CONTENT}
			</span>

			<button type="submit" disabled={submitting || draftError !== null}>
				{submitting ? 'Publicando…' : 'Publicar'}
			</button>
		</div>

		{#if error}
			<p class="error" role="alert">{error}</p>
		{/if}
	</form>
</section>

<style>
	.composer {
		display: grid;
		gap: 0.9rem;
		max-width: 46rem;
		margin: 0 auto 1.5rem;
		border: 1px solid #2b3158;
		border-radius: 1rem;
		padding: 1.15rem;
		background: linear-gradient(145deg, #14182f, #0e1124);
	}

	.composer-head {
		display: flex;
		align-items: center;
		gap: 0.75rem;
	}

	.avatar {
		display: grid;
		width: 2.5rem;
		height: 2.5rem;
		flex: 0 0 auto;
		place-items: center;
		border-radius: 50%;
		background: #7351ed;
		color: #fff;
		font: 800 0.95rem var(--app-font-display);
	}

	.identity {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
	}

	.identity strong {
		color: #edf0fa;
		font: 750 0.92rem var(--app-font-display);
	}

	.identity span {
		color: #8490ad;
		font-size: 0.74rem;
	}

	.composer-form {
		display: grid;
		gap: 0.8rem;
	}

	textarea {
		width: 100%;
		box-sizing: border-box;
		resize: vertical;
		border: 1px solid #2b3158;
		border-radius: 0.85rem;
		padding: 0.85rem 1rem;
		background: #10152c;
		color: #edf0fa;
		font: 500 0.9rem var(--app-font-display);
		line-height: 1.55;
		outline: none;
	}

	textarea::placeholder {
		color: #66718c;
	}

	textarea:focus-visible {
		border-color: #7859ff;
		box-shadow: 0 0 0 2px rgba(120, 89, 255, 0.22);
	}

	.composer-actions {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
	}

	.project-field select {
		border: 1px solid #2b3158;
		border-radius: 0.6rem;
		padding: 0.45rem 0.6rem;
		background: #10152c;
		color: #b9c3dc;
		font: 600 0.74rem var(--app-font-display);
		outline: none;
	}

	.project-field select:focus-visible {
		border-color: #7859ff;
	}

	.counter {
		margin-left: auto;
		color: #66718c;
		font-size: 0.72rem;
		font-variant-numeric: tabular-nums;
	}

	.counter.over-limit {
		color: #ff9cae;
	}

	button[type='submit'] {
		border: 0;
		border-radius: 0.7rem;
		padding: 0.55rem 1.1rem;
		background: linear-gradient(135deg, #8164ff, #6642de);
		color: #fff;
		cursor: pointer;
		font: 750 0.8rem var(--app-font-display);
		transition: opacity 0.15s;
	}

	button[type='submit']:disabled {
		cursor: not-allowed;
		opacity: 0.5;
	}

	.error {
		margin: 0;
		color: #ff9cae;
		font-size: 0.8rem;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0 0 0 0);
		white-space: nowrap;
	}

	@media (max-width: 640px) {
		.counter {
			margin-left: 0;
		}

		button[type='submit'] {
			width: 100%;
		}
	}
</style>
