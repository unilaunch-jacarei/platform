<script lang="ts">
	let { html }: { html: string | null } = $props();
</script>

{#if html}
	<!-- O HTML já vem renderizado e sanitizado pelo servidor. -->
	<article class="markdown">{@html html}</article>
{/if}

<style>
	.markdown {
		color: var(--foreground);
		font: 400 0.9rem/1.65 var(--app-font-body);
		overflow-wrap: anywhere;
	}

	.markdown :global(p) {
		margin: 0 0 0.8em;
	}

	.markdown :global(p:last-child) {
		margin-bottom: 0;
	}

	.markdown :global(strong) {
		color: var(--foreground);
		font-weight: 700;
	}

	.markdown :global(em) {
		font-style: italic;
	}

	.markdown :global(ul),
	.markdown :global(ol) {
		margin: 0 0 0.8em;
		padding-left: 1.35rem;
	}

	.markdown :global(li) {
		margin: 0.2em 0;
	}

	.markdown :global(li::marker) {
		color: var(--primary-text);
	}

	.markdown :global(blockquote) {
		margin: 0 0 0.8em;
		border-left: 3px solid var(--border-strong);
		padding: 0.15rem 0 0.15rem 0.85rem;
		color: var(--muted-foreground);
	}

	.markdown :global(code) {
		border-radius: 0.35rem;
		padding: 0.1rem 0.3rem;
		background: var(--surface-soft);
		color: var(--foreground);
		font: 0.85em/1.5 var(--app-font-mono);
	}

	.markdown :global(pre) {
		margin: 0 0 0.8em;
		border: 1px solid var(--border);
		border-radius: 0.6rem;
		padding: 0.75rem 0.9rem;
		background: var(--surface-soft);
		overflow-x: auto;
	}

	.markdown :global(pre code) {
		padding: 0;
		background: none;
		font-size: 0.82rem;
	}

	.markdown :global(a) {
		color: var(--primary-text);
		text-decoration: underline;
		text-underline-offset: 0.16em;
	}

	.markdown :global(a:hover) {
		color: var(--primary);
	}

	.markdown :global(a:focus-visible) {
		border-radius: 0.2rem;
		outline: 2px solid var(--primary);
		outline-offset: 2px;
	}

	.markdown :global(hr) {
		margin: 1.1em 0;
		border: 0;
		border-top: 1px solid var(--border);
	}
</style>
