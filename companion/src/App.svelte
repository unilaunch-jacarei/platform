<script lang="ts">
	import { onMount } from 'svelte';
	import { listen, type UnlistenFn } from '@tauri-apps/api/event';
	import BrandIcon from '../../frontend/src/lib/components/atoms/BrandIcon/BrandIcon.svelte';
	import * as companion from './lib/api';
	import { normalizeError } from './lib/api';
	import { formatDuration } from './lib/format';
	import type {
		ActiveSessionView,
		AppConfig,
		ToastMessage,
		User,
		WorkspaceResponse
	} from './lib/types';
	import Login from './lib/components/Login.svelte';
	import Icon from './lib/components/Icon.svelte';
	import Workspace from './lib/components/Workspace.svelte';
	import Toast from './lib/components/Toast.svelte';

	const FALLBACK_CONFIG: AppConfig = {
		platformUrl: 'http://localhost:5173'
	};

	let booting = $state(true);
	let bootError = $state<string | null>(null);
	let fatalError = $state<string | null>(null);
	let user = $state<User | null>(null);
	let config = $state<AppConfig>(FALLBACK_CONFIG);
	let workspace = $state<WorkspaceResponse | null>(null);
	let active = $state<ActiveSessionView | null>(null);
	let stopping = $state(false);
	let now = $state(Date.now());
	let toast = $state<ToastMessage | null>(null);

	let toastTimer: ReturnType<typeof setTimeout> | undefined;
	let unlisteners: UnlistenFn[] = [];

	onMount(() => {
		const clock = setInterval(() => (now = Date.now()), 1000);
		void registerListeners();
		void boot();

		return () => {
			clearInterval(clock);
			if (toastTimer) clearTimeout(toastTimer);
			for (const unlisten of unlisteners) unlisten();
		};
	});

	async function registerListeners() {
		unlisteners.push(
			await listen('work-updated', () => {
				void refreshActive();
			})
		);
		unlisteners.push(
			await listen<{ id: string }>('session-ended', () => {
				active = null;
				void loadWorkspace();
				showToast('success', 'Trabalho encerrado. O tempo foi contabilizado.');
			})
		);
		unlisteners.push(
			await listen('auth-expired', () => {
				user = null;
				active = null;
				workspace = null;
				showToast('warning', 'Sua sessão expirou. Entre novamente.');
			})
		);
		unlisteners.push(
			await listen<ToastMessage>('toast', (event) => {
				showToast(event.payload.level, event.payload.message);
			})
		);
	}

	function showToast(level: ToastMessage['level'], message: string) {
		toast = { level, message };
		if (toastTimer) clearTimeout(toastTimer);
		toastTimer = setTimeout(() => (toast = null), 6000);
	}

	async function boot() {
		booting = true;
		bootError = null;
		fatalError = null;
		try {
			const response = await companion.bootstrap();
			config = response.config;
			user = response.user;
			active = response.activeSession;

			if (response.user) {
				await loadWorkspace();
				if (response.connectionError) {
					showToast('warning', response.connectionError);
				}
			} else {
				bootError = response.connectionError;
			}
		} catch (caught) {
			fatalError = normalizeError(caught).message;
		} finally {
			booting = false;
		}
	}

	async function loadWorkspace() {
		if (!user) return;
		try {
			const response = await companion.getWorkspace();
			workspace = response;
			active = response.activeSession;
		} catch (caught) {
			const error = normalizeError(caught);
			if (error.status === 401) {
				user = null;
				active = null;
				workspace = null;
				showToast('warning', 'Sua sessão expirou. Entre novamente.');
				return;
			}
			showToast('error', error.message);
		}
	}

	async function refreshActive() {
		if (!user) return;
		try {
			const previous = active;
			const next = await companion.getActiveSession();
			active = next;
			if (previous && !next) {
				void loadWorkspace();
			}
		} catch {
			// Eventos de background são melhores esforço; o próximo boot reconcilia.
		}
	}

	async function handleLogin(payload: {
		email: string;
		password: string;
		platformUrl: string;
	}) {
		const result = await companion.login(payload.email, payload.password, payload.platformUrl);
		user = result.user;
		config = result.config;
		bootError = null;
		if (!result.sessionPersisted) {
			showToast(
				'warning',
				'Sua sessão não será lembrada: o cofre de credenciais do sistema não está disponível.'
			);
		} else {
			showToast('success', `Bem-vindo, ${result.user.nome || result.user.email}.`);
		}
		await loadWorkspace();
	}

	async function handleStart(taskId: string) {
		const view = await companion.startWork(taskId);
		active = view;
		await loadWorkspace();
		showToast('success', 'Trabalho iniciado. O timer está rodando.');
	}

	async function handleStop() {
		stopping = true;
		try {
			const session = await companion.stopWork();
			active = null;
			await loadWorkspace();
			showToast(
				'success',
				`Trabalho encerrado. ${formatDuration(session.durationSeconds)} contabilizado(s).`
			);
		} catch (caught) {
			showToast('error', normalizeError(caught).message);
		} finally {
			stopping = false;
		}
	}

	async function handleLogout() {
		if (active) {
			showToast(
				'warning',
				'Encerre o trabalho em andamento antes de sair para não perder a contabilização.'
			);
			return;
		}
		try {
			await companion.logout();
		} catch (caught) {
			showToast('error', normalizeError(caught).message);
		}
		user = null;
		active = null;
		workspace = null;
	}
</script>

{#if booting}
	<main class="splash" aria-busy="true">
		<BrandIcon />
		<p>Preparando seu espaço de trabalho…</p>
	</main>
{:else if fatalError}
	<main class="splash" role="alert">
		<BrandIcon />
		<h1>Não foi possível abrir o Companion</h1>
		<div class="ui-alert boot-error"><Icon name="alert" /> {fatalError}</div>
		<button class="ui-button" type="button" onclick={() => void boot()}>Tentar novamente</button>
	</main>
{:else if !user}
	<Login
		initialPlatformUrl={config.platformUrl}
		initialError={bootError}
		onSubmit={handleLogin}
		onRetry={() => void boot()}
	/>
{:else}
	<Workspace
		{user}
		{active}
		{now}
		{stopping}
		projects={workspace?.projects ?? []}
		tasks={workspace?.tasks ?? []}
		onStart={handleStart}
		onStop={() => void handleStop()}
		onLogout={() => void handleLogout()}
		onRefresh={() => void loadWorkspace()}
	/>
{/if}

{#if toast}
	<Toast {toast} onDismiss={() => (toast = null)} />
{/if}

<style>
	.splash {
		display: grid;
		min-height: 100vh;
		place-content: center;
		justify-items: center;
		gap: 0.7rem;
		padding: 2rem;
		text-align: center;
	}

	.splash p {
		margin: 0;
		color: var(--muted);
	}

	.splash h1 {
		margin: 0.4rem 0 0;
		font: 700 1.25rem var(--app-font-display);
	}

	.boot-error {
		display: flex;
		max-width: 28rem;
		align-items: center;
		gap: 0.5rem;
	}
</style>
