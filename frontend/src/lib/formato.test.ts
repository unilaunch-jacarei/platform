import { expect, test } from 'bun:test';
import { formatarDataHoraSaoPaulo, partesDaDuracao } from './formato.ts';

test('separa horas e minutos de uma duração em segundos', () => {
	expect(partesDaDuracao(0)).toEqual({ horas: 0, minutos: 0 });
	expect(partesDaDuracao(90)).toEqual({ horas: 0, minutos: 1 });
	expect(partesDaDuracao(3600)).toEqual({ horas: 1, minutos: 0 });
	expect(partesDaDuracao(5400)).toEqual({ horas: 1, minutos: 30 });
	expect(partesDaDuracao(-10)).toEqual({ horas: 0, minutos: 0 });
});

test('formata data e hora de São Paulo com o conector escolhido', () => {
	expect(formatarDataHoraSaoPaulo('2026-12-12T12:00:00Z')).toBe('12/12/2026 09:00');
	expect(formatarDataHoraSaoPaulo('2026-12-12T12:00:00Z', ' às ')).toBe('12/12/2026 às 09:00');
	expect(formatarDataHoraSaoPaulo('2026-01-01T02:30:00Z')).toBe('31/12/2025 23:30');
	expect(formatarDataHoraSaoPaulo('não é data')).toBe('');
});
