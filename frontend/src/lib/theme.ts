/**
 * Tema da área autenticada (dark neutro por padrão, com toggle para Light Mode).
 *
 * A preferência vive em `localStorage` (ADR 0002, item 8) e é aplicada como
 * classe no elemento raiz (`<html>`), onde `_themes.css` define os tokens do
 * tema. O módulo é puro e aceita `storage`/`root` injetados para testes e SSR.
 */

export type Theme = 'dark' | 'light';

export const THEME_STORAGE_KEY = 'unilaunch-theme';

export const DEFAULT_THEME: Theme = 'dark';

type ThemeStorage = Pick<Storage, 'getItem' | 'setItem'>;

export type ThemeEnvironment = {
	storage?: ThemeStorage | null;
	root?: Pick<HTMLElement, 'classList'> | null;
};

function defaultStorage(): ThemeStorage | null {
	if (typeof localStorage === 'undefined') return null;
	return localStorage;
}

function defaultRoot(): Pick<HTMLElement, 'classList'> | null {
	if (typeof document === 'undefined') return null;
	return document.documentElement;
}

function isTheme(value: unknown): value is Theme {
	return value === 'dark' || value === 'light';
}

function resolveEnvironment(env: ThemeEnvironment = {}) {
	return {
		storage: env.storage === undefined ? defaultStorage() : env.storage,
		root: env.root === undefined ? defaultRoot() : env.root
	};
}

/** Lê a preferência persistida; qualquer valor inválido/indisponível cai em dark. */
export function getTheme(env: ThemeEnvironment = {}): Theme {
	const { storage } = resolveEnvironment(env);
	if (!storage) return DEFAULT_THEME;
	try {
		const stored = storage.getItem(THEME_STORAGE_KEY);
		return isTheme(stored) ? stored : DEFAULT_THEME;
	} catch {
		return DEFAULT_THEME;
	}
}

/** Aplica visualmente o tema no elemento raiz (troca as classes `dark`/`light`). */
export function applyTheme(theme: Theme, env: ThemeEnvironment = {}): void {
	const { root } = resolveEnvironment(env);
	if (!root) return;
	root.classList.remove('dark', 'light');
	root.classList.add(theme);
}

/** Persiste o tema e o aplica. */
export function setTheme(theme: Theme, env: ThemeEnvironment = {}): Theme {
	const { storage } = resolveEnvironment(env);
	try {
		storage?.setItem(THEME_STORAGE_KEY, theme);
	} catch {
		// storage indisponível (modo privado/SSR): o tema ainda é aplicado na página.
	}
	applyTheme(theme, env);
	return theme;
}

/** Alterna dark <-> light e retorna o novo tema. */
export function toggleTheme(env: ThemeEnvironment = {}): Theme {
	const next: Theme = getTheme(env) === 'dark' ? 'light' : 'dark';
	return setTheme(next, env);
}

/** Aplica o tema persistido na inicialização (ex.: no layout). */
export function initTheme(env: ThemeEnvironment = {}): Theme {
	const theme = getTheme(env);
	applyTheme(theme, env);
	return theme;
}
