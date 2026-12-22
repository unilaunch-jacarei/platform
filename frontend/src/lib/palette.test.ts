import { describe, expect, test } from 'bun:test';
import { avatarTone, initials, PALETTE_TONE_COUNT, projectTone } from './palette';

describe('palette', () => {
	test('avatarTone é determinístico e sempre retorna índice válido 1..N', () => {
		const a1 = avatarTone('Ana Silva');
		const a2 = avatarTone('Ana Silva');
		expect(a1).toEqual(a2);
		expect(a1.index).toBeGreaterThanOrEqual(1);
		expect(a1.index).toBeLessThanOrEqual(PALETTE_TONE_COUNT);
		expect(a1.bgVar).toBe(`var(--avatar-${a1.index}-bg)`);
		expect(a1.fgVar).toBe(`var(--avatar-${a1.index}-fg)`);
	});

	test('avatarTone ignora case e espaços nas pontas', () => {
		expect(avatarTone('  ana silva  ')).toEqual(avatarTone('Ana Silva'));
	});

	test('avatarTone distribui nomes distintos por múltiplos tons', () => {
		const names = [
			'Ana Silva',
			'Bruno Costa',
			'Carla Souza',
			'Diego Lima',
			'Elena Rocha',
			'Felipe Mendes',
			'Gabriela Dias',
			'Henrique Alves',
			'Isabela Nunes',
			'João Pereira',
			'Lucas Martins',
			'Marina Oliveira'
		];
		const distinct = new Set(names.map((n) => avatarTone(n).index));
		expect(distinct.size).toBeGreaterThanOrEqual(4);
	});

	test('projectTone é determinístico e retorna tokens de projeto', () => {
		const p1 = projectTone('projeto-uni-1');
		const p2 = projectTone('projeto-uni-1');
		expect(p1).toEqual(p2);
		expect(p1.index).toBeGreaterThanOrEqual(1);
		expect(p1.index).toBeLessThanOrEqual(PALETTE_TONE_COUNT);
		expect(p1.bgVar).toBe(`var(--project-tone-${p1.index}-bg)`);
		expect(p1.fgVar).toBe(`var(--project-tone-${p1.index}-fg)`);
	});

	test('initials extrai até 2 letras de nomes e projetos', () => {
		expect(initials('Ana Silva')).toBe('AS');
		expect(initials('Ana Maria Silva')).toBe('AS');
		expect(initials('UniLaunch')).toBe('UN');
		expect(initials('  ')).toBe('?');
		expect(initials('')).toBe('?');
	});
});
