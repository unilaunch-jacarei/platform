import { expect, test } from 'bun:test';
import { readFileSync } from 'node:fs';

/**
 * Contraste AA (WCAG 2.1, 4.5:1 para texto normal) nos pares texto/fundo
 * declarados em `_themes.css`, nos temas dark (padrão) e light.
 *
 * Resolve o valor computado de cada token a partir do CSS real, seguindo
 * `var(--x)` e `color-mix(in srgb, A p%, B)`. Não reimplementa a paleta:
 * lê o arquivo que os componentes consomem.
 */

const THEMES_CSS = readFileSync(
	new URL('./styles/0-settings/_themes.css', import.meta.url),
	'utf8'
);

type Color = { r: number; g: number; b: number; a: number };

/** Extrai os blocos de declaração relevantes e seu seletor. */
function parseBlocks(css: string): { selector: string; decls: Record<string, string> }[] {
	const stripped = css.replace(/\/\*[\s\S]*?\*\//g, '');
	const blocks: { selector: string; decls: Record<string, string> }[] = [];
	const blockRe = /([^{}]+)\{([^{}]+)\}/g;
	for (const match of stripped.matchAll(blockRe)) {
		const selector = match[1].trim();
		const decls: Record<string, string> = {};
		for (const line of match[2].split(';')) {
			const idx = line.indexOf(':');
			if (idx < 0) continue;
			const key = line.slice(0, idx).trim();
			const value = line.slice(idx + 1).trim();
			if (key.startsWith('--')) decls[key] = value;
		}
		blocks.push({ selector, decls });
	}
	return blocks;
}

const blocks = parseBlocks(THEMES_CSS);

/** Mapa final de tokens para um tema (dark = :root sem html.light; light = :root + html.light). */
function tokenMap(theme: 'dark' | 'light'): Record<string, string> {
	const map: Record<string, string> = {};
	for (const block of blocks) {
		const isRoot = block.selector === ':root';
		const isDark = block.selector.includes(':root.dark') || block.selector.includes('body.dark');
		const isLight = block.selector.includes('html.light') || block.selector.includes('body.light');
		if (isRoot || (theme === 'dark' && isDark) || (theme === 'light' && isLight)) {
			Object.assign(map, block.decls);
		}
	}
	return map;
}

const dark = tokenMap('dark');
const light = tokenMap('light');

function parseColor(value: string, map: Record<string, string>, depth = 0): Color | null {
	if (depth > 20) return null;
	const v = value.trim();
	const hex = /^#([0-9a-fA-F]{3,8})$/.exec(v);
	if (hex) {
		let h = hex[1];
		if (h.length === 3) h = h.split('').map((c) => c + c).join('');
		if (h.length === 4) h = h.split('').map((c) => c + c).join('');
		if (h.length === 6) {
			return { r: parseInt(h.slice(0, 2), 16), g: parseInt(h.slice(2, 4), 16), b: parseInt(h.slice(4, 6), 16), a: 1 };
		}
		if (h.length === 8) {
			return {
				r: parseInt(h.slice(0, 2), 16),
				g: parseInt(h.slice(2, 4), 16),
				b: parseInt(h.slice(4, 6), 16),
				a: parseInt(h.slice(6, 8), 16) / 255
			};
		}
	}
	const rgba = /^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s*,\s*([\d.]+))?\s*\)$/.exec(v);
	if (rgba) {
		return { r: +rgba[1], g: +rgba[2], b: +rgba[3], a: rgba[4] === undefined ? 1 : +rgba[4] };
	}
	const varRef = /^var\((--[a-z0-9-]+)\)$/.exec(v);
	if (varRef) {
		const ref = map[varRef[1]];
		return ref ? parseColor(ref, map, depth + 1) : null;
	}
	const mix = /^color-mix\(\s*in srgb\s*,\s*(.+?)\s+([\d.]+)%\s*,\s*(.+?)\s*\)$/s.exec(v);
	if (mix) {
		const a = parseColor(mix[1], map, depth + 1);
		const b = parseColor(mix[3], map, depth + 1);
		if (!a || !b) return null;
		const p = +mix[2] / 100;
		return {
			r: a.r * p + b.r * (1 - p),
			g: a.g * p + b.g * (1 - p),
			b: a.b * p + b.b * (1 - p),
			a: a.a * p + b.a * (1 - p)
		};
	}
	return null;
}

function channel(c: number) {
	const s = c / 255;
	return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

function luminance(c: Color): number {
	return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
}

function contrast(foreground: Color, background: Color): number {
	const l1 = luminance(foreground);
	const l2 = luminance(background);
	const hi = Math.max(l1, l2);
	const lo = Math.min(l1, l2);
	return (hi + 0.05) / (lo + 0.05);
}

function resolve(map: Record<string, string>, token: string): Color {
	const value = map[token];
	expect(value, `token ${token} não definido`).toBeDefined();
	const color = parseColor(value, map);
	expect(color, `token ${token} não resolve para cor (${value})`).not.toBeNull();
	// Fundo com alfa é achatado sobre a superfície da página.
	if (color && color.a < 1) {
		const page = parseColor(map['--surface-page'], map)!;
		return {
			r: color.r * color.a + page.r * (1 - color.a),
			g: color.g * color.a + page.g * (1 - color.a),
			b: color.b * color.a + page.b * (1 - color.a),
			a: 1
		};
	}
	return color!;
}

/** Pares texto/fundo que a UI usa de fato (tema dark e light). */
const PAIRS: [string, string][] = [
	['--foreground', '--surface-page'],
	['--foreground', '--card'],
	['--card-foreground', '--card'],
	['--text-strong', '--card'],
	['--muted-foreground', '--card'],
	['--text-subtle', '--card'],
	['--primary-foreground', '--primary'],
	['--accent-foreground', '--accent'],
	['--brand-fg', '--brand'],
	['--destructive-foreground', '--destructive'],
	['--state-danger', '--card'],
	['--state-success', '--card'],
	['--state-warning', '--card'],
	['--state-info', '--card'],
	['--priority-low', '--kanban-card-bg'],
	['--priority-medium', '--kanban-card-bg'],
	['--priority-high', '--kanban-card-bg'],
	['--priority-urgent', '--kanban-card-bg'],
	['--clock-action-fg', '--clock-action-bg'],
	['--clock-stop-fg', '--clock-stop-bg'],
	['--alert-danger-fg', '--alert-danger-bg'],
	['--alert-success-fg', '--alert-success-bg'],
	['--topbar-fg', '--topbar-bg'],
	['--rail-fg', '--rail-bg'],
	['--rail-fg-muted', '--rail-bg'],
	['--dock-fg', '--dock-bg'],
	['--dock-fg-muted', '--dock-bg'],
	['--social-accent', '--card'],
	['--social-accent', '--social-accent-soft'],
	['--rarity-comum', '--card'],
	['--rarity-comum', '--rarity-comum-soft'],
	['--rarity-rara', '--card'],
	['--rarity-rara', '--rarity-rara-soft'],
	['--rarity-epica', '--card'],
	['--rarity-epica', '--rarity-epica-soft'],
	['--rarity-lendaria', '--card'],
	['--rarity-lendaria', '--rarity-lendaria-soft'],
	['--avatar-1-fg', '--avatar-1-bg'],
	['--avatar-2-fg', '--avatar-2-bg'],
	['--avatar-3-fg', '--avatar-3-bg'],
	['--avatar-4-fg', '--avatar-4-bg'],
	['--avatar-5-fg', '--avatar-5-bg'],
	['--avatar-6-fg', '--avatar-6-bg'],
	['--avatar-7-fg', '--avatar-7-bg'],
	['--avatar-8-fg', '--avatar-8-bg'],
	['--project-tone-1-fg', '--project-tone-1-bg'],
	['--project-tone-2-fg', '--project-tone-2-bg'],
	['--project-tone-3-fg', '--project-tone-3-bg'],
	['--project-tone-4-fg', '--project-tone-4-bg'],
	['--project-tone-5-fg', '--project-tone-5-bg'],
	['--project-tone-6-fg', '--project-tone-6-bg'],
	['--project-tone-7-fg', '--project-tone-7-bg'],
	['--project-tone-8-fg', '--project-tone-8-bg']
];

test('contraste AA (4.5:1) nos pares texto/fundo do tema dark', () => {
	const failures: string[] = [];
	for (const [fg, bg] of PAIRS) {
		const ratio = contrast(resolve(dark, fg), resolve(dark, bg));
		if (ratio < 4.5) failures.push(`${fg} sobre ${bg}: ${ratio.toFixed(2)}`);
	}
	expect(failures, `Pares com contraste abaixo de AA (dark):\n${failures.join('\n')}`).toEqual([]);
});

test('contraste AA (4.5:1) nos pares texto/fundo do tema light', () => {
	const failures: string[] = [];
	for (const [fg, bg] of PAIRS) {
		const ratio = contrast(resolve(light, fg), resolve(light, bg));
		if (ratio < 4.5) failures.push(`${fg} sobre ${bg}: ${ratio.toFixed(2)}`);
	}
	expect(failures, `Pares com contraste abaixo de AA (light):\n${failures.join('\n')}`).toEqual([]);
});

test('dark e light têm paletas distintas (o toggle muda os tokens)', () => {
	const darkCard = resolve(dark, '--card');
	const lightCard = resolve(light, '--card');
	expect(contrast(darkCard, lightCard)).toBeGreaterThan(10);
});

test('nenhum token tem autorreferência cíclica nem declaração duplicada', () => {
	const stripped = THEMES_CSS.replace(/\/\*[\s\S]*?\*\//g, '');
	const blockRe = /([^{}]+)\{([^{}]+)\}/g;
	const cycles: string[] = [];
	const duplicates: string[] = [];
	for (const match of stripped.matchAll(blockRe)) {
		const selector = match[1].trim();
		const seen = new Set<string>();
		for (const line of match[2].split(';')) {
			const idx = line.indexOf(':');
			if (idx < 0) continue;
			const key = line.slice(0, idx).trim();
			const value = line.slice(idx + 1).trim();
			if (!key.startsWith('--')) continue;
			if (seen.has(key)) duplicates.push(`${selector}: ${key}`);
			seen.add(key);
			if (value === `var(${key})`) cycles.push(`${selector}: ${key} -> ${value}`);
		}
	}
	expect(cycles, `Tokens com autorreferência cíclica:\n${cycles.join('\n')}`).toEqual([]);
	expect(duplicates, `Tokens duplicados no mesmo bloco:\n${duplicates.join('\n')}`).toEqual([]);
});
