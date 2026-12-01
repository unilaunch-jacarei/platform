<script lang="ts">
	import type { ToastMessage } from '../types';
	import Icon from './Icon.svelte';

	const statusIcons = { info: 'info', success: 'check', warning: 'alert', error: 'alert' } as const;

	let { toast, onDismiss }: { toast: ToastMessage; onDismiss: () => void } = $props();
</script>

<div class="toast {toast.level}" role="status" aria-live="polite">
	<span class="status-icon"><Icon name={statusIcons[toast.level]} size={18} /></span>
	<p>{toast.message}</p>
	<button class="ui-button ui-button--icon" type="button" aria-label="Fechar aviso" onclick={onDismiss}>
		<Icon name="close" />
	</button>
</div>

<style>
	.toast {
		position: fixed;
		z-index: 90;
		right: 1.25rem;
		bottom: 1.25rem;
		display: flex;
		align-items: center;
		gap: 0.65rem;
		width: min(26rem, calc(100vw - 2.5rem));
		border: 1px solid var(--border-strong);
		border-radius: var(--app-radius-lg);
		padding: 0.8rem 0.9rem;
		background: var(--popover);
		box-shadow: var(--app-shadow-card);
		animation: toast-in 180ms ease-out;
	}

	.toast p {
		flex: 1;
		margin: 0;
		color: var(--popover-foreground);
		font-size: 0.8125rem;
		overflow-wrap: anywhere;
	}

	.toast button {
		width: 1.75rem;
		min-height: 1.75rem;
		border-color: transparent;
		color: var(--muted);
	}

	.status-icon {
		display: flex;
		color: var(--accent-text);
	}

	.toast.success .status-icon {
		color: var(--positive);
	}

	.toast.warning .status-icon {
		color: var(--warning);
	}

	.toast.error .status-icon {
		color: var(--danger);
	}

	@keyframes toast-in {
		from {
			transform: translateY(0.5rem);
			opacity: 0;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.toast {
			animation: none;
		}
	}
</style>
