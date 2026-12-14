<script lang="ts">
	import { onMount } from 'svelte';
	import { listen, type UnlistenFn } from '@tauri-apps/api/event';
	import BrandIcon from '@unilaunch/ui/BrandIcon.svelte';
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
	import CaptureSetup from './lib/components/CaptureSetup.svelte';
	import Icon from './lib/components/Icon.svelte';
	import Workspace from './lib/components/Workspace.svelte';
	import Toast from './lib/components/Toast.svelte';

	const FALLBACK_CONFIG: AppConfig = {
		platformUrl: 'http://localhost:5173',
		capturePermissionGranted: false
	};

	let booting = $state(true);
	let bootError = $state<string | null>(null);
	let fatalError = $state<string | null>(null);
	let captureCheckBusy = $state(false);
	let captureCheckError = $state<string | null>(null);
	let user = $state<User | null>(null);
	let config = $state<AppConfig>(FALLBACK_CONFIG);
	let workspace = $state<WorkspaceResponse | null>(null);
	let active = $state<ActiveSessionView | null>(null);
	let stopping = $state(false);
	let now = $state(Date.now());
	let toast = $state<ToastMessage | null>(null);
	let unlocked = $state<companion.EarnedBadge[]>([]);
	let viewingBadge = $state(false);
	let audioContext: AudioContext | undefined;
	let checkingBadges = false;

	function enableBadgeAudio() {
		try {
			audioContext ??= new AudioContext();
			void audioContext.resume().catch(() => {});
		} catch {
			// The visual notification remains available without audio.
		}
	}

	function playBadgeSound() {
		const audio = audioContext;
		if (audio?.state !== 'running') return;
		const start = audio.currentTime;
		for (const [index, frequency] of [523.25, 659.25, 783.99, 1046.5].entries()) {
			const note = audio.createOscillator();
			const volume = audio.createGain();
			const time = start + index * 0.09;
			note.frequency.value = frequency;
			volume.gain.setValueAtTime(0, time);
			volume.gain.linearRampToValueAtTime(0.08, time + 0.025);
			volume.gain.exponentialRampToValueAtTime(0.001, time + 0.32);
			note.connect(volume).connect(audio.destination);
			note.start(time);
			note.stop(time + 0.33);
		}
	}

	async function checkBadges() {
		const userId = user?.id;
		if (!userId || checkingBadges) return;
		checkingBadges = true;
		try {
			const badges = await companion.evaluateBadges();
			if (user?.id !== userId || !badges.length) return;
			unlocked = [...unlocked, ...badges];
			playBadgeSound();
		} catch {
			// Badge evaluation can be retried after the next session.
		} finally {
			checkingBadges = false;
		}
	}

	let toastTimer: ReturnType<typeof setTimeout> | undefined;
	let unlisteners: UnlistenFn[] = [];

	onMount(() => {
		const clock = setInterval(() => (now = Date.now()), 1000);
		void registerListeners();
		void boot();

		return () => {
			clearInterval(clock);
			void audioContext?.close().catch(() => {});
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
				void checkBadges();
				showToast('success', 'Trabalho encerrado. O tempo foi contabilizado.');
			})
		);
		unlisteners.push(
			await listen('auth-expired', () => {
				user = null;
				unlocked = [];
				viewingBadge = false;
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

	async function handleVerifyCapturePermission() {
		if (captureCheckBusy) return;
		captureCheckBusy = true;
		captureCheckError = null;
		try {
			const updated = await companion.verifyCapturePermission();
			config = updated;
			showToast('success', 'Captura de tela autorizada.');
		} catch (caught) {
			captureCheckError = normalizeError(caught).message;
		} finally {
			captureCheckBusy = false;
		}
	}

	async function handleStart(taskId: string) {
		enableBadgeAudio();
		const view = await companion.startWork(taskId);
		active = view;
		await loadWorkspace();
		showToast('success', 'Trabalho iniciado. O timer está rodando.');
	}

	async function handleStop() {
		enableBadgeAudio();
		stopping = true;
		try {
			const session = await companion.stopWork();
			active = null;
			void checkBadges();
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
		captureCheckError = null;
		unlocked = [];
		viewingBadge = false;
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
{:else if !config.capturePermissionGranted}
	<CaptureSetup
		{user}
		busy={captureCheckBusy}
		error={captureCheckError}
		onVerify={() => void handleVerifyCapturePermission()}
		onLogout={() => void handleLogout()}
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

{#if user && unlocked[0]}
	{@const achievement = unlocked[0]}
	<aside class="badge-notification" aria-label="Conquista desbloqueada">
		{#if viewingBadge}
			<div class="badge-reveal {achievement.badge.tier}" aria-hidden="true">
				{#if achievement.badge.relief_svg}
					<span class="badge-relief" style:mask-image={`url("data:image/svg+xml,${encodeURIComponent(achievement.badge.relief_svg)}")`}></span>
				{:else}
					★
				{/if}
			</div>
		{/if}
		<p role="status">Conquista desbloqueada · <strong>{achievement.badge.name}</strong></p>
		{#if viewingBadge}
			<button class="ui-button" type="button" onclick={() => {
				viewingBadge = false;
				unlocked = unlocked.slice(1);
			}}>Concluir</button>
		{:else}
			<button class="ui-button" type="button" onclick={() => viewingBadge = true}>Ver conquista</button>
		{/if}
	</aside>
{/if}

{#if toast}
	<Toast {toast} onDismiss={() => (toast = null)} />
{/if}

<style>
	.badge-notification {
		position: fixed;
		z-index: 10;
		inset: 1rem 1rem auto auto;
		max-width: calc(100vw - 2rem);
		padding: 1rem;
		border: 1px solid #8b79dd;
		border-radius: 1rem;
		background: #16142a;
		color: #faf8ff;
		text-align: center;
		box-shadow: 0 12px 34px #0006;
	}

	.badge-reveal {
		--shine: #dce4fb;
		display: grid;
		place-items: center;
		width: 5rem;
		aspect-ratio: 1;
		margin: 0 auto;
		border: 4px double var(--shine);
		border-radius: 50%;
		background: radial-gradient(circle at 35% 25%, #fffc, transparent 65%), #24284d;
		color: var(--shine);
		box-shadow: 0 0 1.5rem var(--shine);
		font-size: 2rem;
		animation: badge-reveal .65s cubic-bezier(.2,.75,.3,1);
	}

	.badge-reveal.rare { --shine: #84dcff; }
	.badge-reveal.legendary { --shine: #ffce66; }

	.badge-relief {
		width: 55%;
		aspect-ratio: 1;
		background: var(--shine);
		mask-position: center;
		mask-repeat: no-repeat;
		mask-size: contain;
	}

	@keyframes badge-reveal {
		from { opacity: 0; transform: perspective(400px) rotateY(-160deg) scale(.55); }
		75% { transform: perspective(400px) rotateY(12deg) scale(1.08); }
	}

	@media (prefers-reduced-motion: reduce) {
		.badge-reveal { animation: none; }
	}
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
