import { beforeEach, describe, expect, test } from 'bun:test';
import {
	applyTheme,
	getTheme,
	initTheme,
	setTheme,
	THEME_COLORS,
	THEME_STORAGE_KEY,
	toggleTheme,
	type Theme
} from './theme';

type FakeStorage = {
	getItem(key: string): string | null;
	setItem(key: string, value: string): void;
	removeItem(key: string): void;
};

function createStorage(initial: Record<string, string> = {}): FakeStorage {
	const data = new Map(Object.entries(initial));
	return {
		getItem: (key) => data.get(key) ?? null,
		setItem: (key, value) => {
			data.set(key, value);
		},
		removeItem: (key) => {
			data.delete(key);
		}
	};
}

function createElement() {
	const classes = new Set<string>();
	return {
		classList: {
			add: (name: string) => classes.add(name),
			remove: (...names: string[]) => names.forEach((name) => classes.delete(name)),
			contains: (name: string) => classes.has(name)
		},
		has: (name: string) => classes.has(name)
	};
}

let storage: FakeStorage;
let element: ReturnType<typeof createElement>;

beforeEach(() => {
	storage = createStorage();
	element = createElement();
});

/** Módulo sob teste com ambiente (document/localStorage) injetado. */
function withEnv() {
	applyTheme(getTheme({ storage, root: element as unknown as HTMLElement }), {
		storage,
		root: element as unknown as HTMLElement
	});
	return {
		getTheme: (): Theme => getTheme({ storage, root: element as unknown as HTMLElement }),
		setTheme: (theme: Theme) =>
			setTheme(theme, { storage, root: element as unknown as HTMLElement }),
		applyTheme: (theme: Theme) =>
			applyTheme(theme, { storage, root: element as unknown as HTMLElement })
	};
}

describe('tema', () => {
	test('default é dark quando não há preferência persistida', () => {
		expect(withEnv().getTheme()).toBe('dark');
	});

	test('lê a preferência persistida em localStorage', () => {
		storage = createStorage({ [THEME_STORAGE_KEY]: 'light' });
		expect(withEnv().getTheme()).toBe('light');
	});

	test('ignora valor inválido persistido e cai no default dark', () => {
		storage = createStorage({ [THEME_STORAGE_KEY]: 'neon' });
		expect(withEnv().getTheme()).toBe('dark');
	});

	test('setTheme persiste no localStorage e aplica a classe no elemento raiz', () => {
		const env = withEnv();
		env.setTheme('light');
		expect(storage.getItem(THEME_STORAGE_KEY)).toBe('light');
		expect(element.has('light')).toBe(true);
		expect(element.has('dark')).toBe(false);

		env.setTheme('dark');
		expect(storage.getItem(THEME_STORAGE_KEY)).toBe('dark');
		expect(element.has('dark')).toBe(true);
		expect(element.has('light')).toBe(false);
	});

	test('getTheme reflete o valor atual persistido', () => {
		const env = withEnv();
		env.setTheme('light');
		expect(env.getTheme()).toBe('light');
	});

	test('applyTheme aplica sem persistir quando não há storage', () => {
		applyTheme('light', { root: element as unknown as HTMLElement });
		expect(element.has('light')).toBe(true);
	});

	test('é resiliente a localStorage indisponível (ex.: SSR/privado)', () => {
		const throwingStorage = {
			getItem: () => {
				throw new Error('storage indisponível');
			},
			setItem: () => {
				throw new Error('storage indisponível');
			},
			removeItem: () => {}
		};
		expect(() => withEnv()).not.toThrow();
		expect(withEnv().getTheme()).toBe('dark');
		expect(() =>
			setTheme('light', {
				storage: throwingStorage as unknown as Storage,
				root: element as unknown as HTMLElement
			})
		).not.toThrow();
	});

	test('sincroniza <meta name="theme-color"> em initTheme, setTheme e toggleTheme', () => {
		const attrs = new Map<string, string>();
		const meta = {
			setAttribute: (name: string, value: string) => {
				attrs.set(name, value);
			}
		};
		const env = {
			storage,
			root: element as unknown as HTMLElement,
			meta
		};

		expect(initTheme(env)).toBe('dark');
		expect(attrs.get('content')).toBe(THEME_COLORS.dark);

		expect(toggleTheme(env)).toBe('light');
		expect(attrs.get('content')).toBe(THEME_COLORS.light);
		expect(element.has('light')).toBe(true);

		setTheme('dark', env);
		expect(attrs.get('content')).toBe(THEME_COLORS.dark);
		expect(element.has('dark')).toBe(true);
	});
});
