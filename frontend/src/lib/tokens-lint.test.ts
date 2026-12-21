import { expect, test } from 'bun:test';
import { Glob } from 'bun';
import { readFileSync } from 'node:fs';
import { relative } from 'node:path';

/**
 * Lint de tokens (ADR 0002, item 8): cores vivem em `_themes.css`; nenhum
 * componente `.svelte` pode carregar hex, `rgb()`/`rgba()`, `hsl()`/`hsla()`
 * ou `oklch()` literais — só tokens (`var(--…)` ou classes Tailwind geradas
 * pelo `@theme`).
 *
 * Exceção: assets SVG (`.svg`), que não são componentes.
 */

const SRC_ROOT = new URL('../', import.meta.url).pathname;

// Cor literal: hex com 3, 4, 6 ou 8 dígitos (não seguido de outro caractere de
// identificador, para não confundir com `#main`), ou função de cor com argumentos.
const COLOR_LITERAL =
	/#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})(?![0-9a-zA-Z_-])|(?:rgba?|hsla?|oklch)\([^)]*\)/g;

type Finding = { match: string; line: number };

/** Referência a id de SVG (`url(#x)`, `href="#x"`), não a cor. */
const SVG_ID_CONTEXT = /(?:url\(\s*|href\s*=\s*|id\s*=\s*)["']?$/;

export function findColorLiterals(source: string): Finding[] {
	const findings: Finding[] = [];
	for (const match of source.matchAll(COLOR_LITERAL)) {
		const index = match.index ?? 0;
		const value = match[0];
		const before = source.slice(Math.max(0, index - 8), index);
		if (value.startsWith('#') && SVG_ID_CONTEXT.test(before)) continue;
		// `#123`/`#174`: referência a issue/id (só dígitos), não cor.
		if (/^#[0-9]+$/.test(value)) continue;
		const line = source.slice(0, index).split('\n').length;
		findings.push({ match: value, line });
	}
	return findings;
}

async function scanSvelteFiles(root: string) {
	const offenders: { path: string; findings: Finding[] }[] = [];
	for await (const file of new Glob('**/*.svelte').scan(root)) {
		const path = `${root}${file}`;
		const findings = findColorLiterals(readFileSync(path, 'utf8'));
		if (findings.length > 0) offenders.push({ path, findings });
	}
	return offenders;
}

test('nenhum componente .svelte usa hex/rgb()/hsl() literal (só tokens)', async () => {
	const offenders = await scanSvelteFiles(SRC_ROOT);
	const summary = offenders
		.map(({ path, findings }) => {
			const rel = relative(SRC_ROOT, path);
			return findings.map(({ match, line }) => `${rel}:${line} → ${match}`).join('\n');
		})
		.join('\n');

	expect(
		offenders,
		`Cores literais em componentes .svelte (use tokens de _themes.css):\n${summary}`
	).toEqual([]);
});

test('o lint detecta hex e rgb() em componente .svelte', () => {
	expect(findColorLiterals('.x { color: #fff; }').map((f) => f.match)).toEqual(['#fff']);
	expect(
		findColorLiterals('.x { background: rgba(0, 0, 0, 0.5); }').map((f) => f.match)
	).toEqual(['rgba(0, 0, 0, 0.5)']);
	expect(findColorLiterals('.x { color: #7859ff; }').map((f) => f.match)).toEqual(['#7859ff']);
	expect(findColorLiterals('// #174 issue').map((f) => f.match)).toEqual([]);
	expect(findColorLiterals('.x { color: hsl(0 0% 100%); }').map((f) => f.match)).toEqual([
		'hsl(0 0% 100%)'
	]);
	// linha reportada corretamente
	expect(findColorLiterals('a\nb {\n  color: #fff;\n}')[0]?.line).toBe(3);
});

test('o lint não marca tokens nem ids de SVG', () => {
	expect(
		findColorLiterals('.x { color: var(--foreground); background: var(--surface-card); }')
	).toEqual([]);
	expect(findColorLiterals('<use href="#arrow" />')).toEqual([]);
	expect(findColorLiterals('<path id="arrow" />')).toEqual([]);
	expect(findColorLiterals('.x { background: url(#grad); }')).toEqual([]);
	expect(findColorLiterals('.x { color: #main; }')).toEqual([]);
});

test('assets SVG não são varridos pelo lint', async () => {
	// `.svg` não é componente; as cores de asset podem ser literais.
	expect(findColorLiterals(readFileSync(new URL('./assets/favicon.svg', import.meta.url), 'utf8')).length).toBeGreaterThan(0);
	const offenders = await scanSvelteFiles(SRC_ROOT);
	expect(offenders.some(({ path }) => path.endsWith('.svg'))).toBe(false);
});
