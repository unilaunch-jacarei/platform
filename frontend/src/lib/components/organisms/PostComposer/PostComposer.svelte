<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import ImagemDePerfil from '#lib/components/molecules/ImagemDePerfil/ImagemDePerfil.svelte';
	import { MAX_POST_CONTENT, postContentError } from '#lib/social.ts';

	type ProjectOption = { id: string; title: string };
	type ComposerUser = {
		id: string;
		nome: string;
		email: string;
		imagem?: { versao: string } | null;
	};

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
		<span class="avatar">
			<ImagemDePerfil
				nome={user.nome}
				email={user.email}
				imagem={user.imagem ?? null}
				tamanho={64}
				classe="h-full w-full"
			/>
		</span>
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
		border: 1px solid var(--border);
		border-radius: 0.5rem;
		padding: 1.15rem;
		background: linear-gradient(145deg, var(--card), var(--card));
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
		overflow: hidden;
		border-radius: 50%;
		background: var(--primary);
		color: var(--primary-foreground);
		font: 800 0.95rem var(--app-font-display);
	}

	.identity {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
	}

	.identity strong {
		color: var(--foreground);
		font: 750 0.92rem var(--app-font-display);
	}

	.identity span {
		color: var(--muted-foreground);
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
		border: 1px solid var(--border);
		border-radius: 0.85rem;
		padding: 0.85rem 1rem;
		background: var(--card);
		color: var(--foreground);
		font: 500 0.9rem var(--app-font-display);
		line-height: 1.55;
		outline: none;
	}

	textarea::placeholder {
		color: var(--muted-foreground);
	}

	textarea:focus-visible {
		border-color: var(--primary);
		box-shadow: 0 0 0 2px rgba(120, 89, 255, 0.22);
	}

	.composer-actions {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 0.75rem;
	}

	.project-field select {
		border: 1px solid var(--border);
		border-radius: 0.6rem;
		padding: 0.45rem 0.6rem;
		background: var(--card);
		color: var(--foreground);
		font: 600 0.74rem var(--app-font-display);
		outline: none;
	}

	.project-field select:focus-visible {
		border-color: var(--primary);
	}

	.counter {
		margin-left: auto;
		color: var(--muted-foreground);
		font-size: 0.72rem;
		font-variant-numeric: tabular-nums;
	}

	.counter.over-limit {
		color: var(--destructive);
	}

	button[type='submit'] {
		border: 0;
		border-radius: 0.7rem;
		padding: 0.55rem 1.1rem;
		background: linear-gradient(135deg, var(--primary), var(--primary));
		color: var(--primary-foreground);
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
		color: var(--destructive);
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
