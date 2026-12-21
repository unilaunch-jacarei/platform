import { beforeEach, describe, expect, test } from 'bun:test';
import {
	derivePresence,
	getPresenca,
	parsePresenca,
	presencaStatusLabel,
	PRESENCA_STORAGE_KEY,
	setPresenca,
	type PresencaPreference
} from './presenca';

type FakeStorage = {
	getItem(key: string): string | null;
	setItem(key: string, value: string): void;
};

function createStorage(initial: Record<string, string> = {}): FakeStorage {
	const data = new Map(Object.entries(initial));
	return {
		getItem: (key) => data.get(key) ?? null,
		setItem: (key, value) => {
			data.set(key, value);
		}
	};
}

let storage: FakeStorage;

beforeEach(() => {
	storage = createStorage();
});

describe('preferência de Presença em localStorage', () => {
	test('sem preferência salva, a pessoa está Online', () => {
		expect(getPresenca({ storage })).toBe('online');
	});

	test('persiste a escolha em localStorage', () => {
		expect(setPresenca('focado', { storage })).toBe('focado');
		expect(storage.getItem(PRESENCA_STORAGE_KEY)).toBe('focado');
		expect(getPresenca({ storage })).toBe('focado');
	});

	test('valor inválido ou storage indisponível cai em online', () => {
		storage.setItem(PRESENCA_STORAGE_KEY, 'dormindo');
		expect(getPresenca({ storage })).toBe('online');
		expect(getPresenca({ storage: null })).toBe('online');
	});
});

describe('derivação da Presença (Ponto ativo > rota)', () => {
	const base = {
		preference: 'online' as PresencaPreference,
		activePonto: null as { boardTitle: string | null } | null,
		pathname: '/'
	};

	test('Ponto ativo vence a rota e descreve a Tarefa com o Companion', () => {
		const result = derivePresence({
			...base,
			activePonto: { boardTitle: 'Portal ONG' },
			pathname: '/projetos/123/quadro'
		});
		expect(result.state).toBe('focused');
		expect(result.activity).toBe('Trabalhando em Portal ONG');
		expect(result.description).toBe('Companion — Ponto ativo em Portal ONG');
	});

	test('sem Ponto ativo, descreve a atividade pela rota', () => {
		const projeto = derivePresence({ ...base, pathname: '/projetos/123/quadro' });
		expect(projeto.state).toBe('online');
		expect(projeto.activity).toBe('No Quadro do Projeto');
		expect(projeto.description).toBeNull();

		const perfil = derivePresence({ ...base, pathname: '/perfil' });
		expect(perfil.activity).toBe('No Currículo Vivo');

		const inicio = derivePresence({ ...base, pathname: '/' });
		expect(inicio.activity).toBe('Explorando o Início');
	});

	test('Companion só aparece na descrição quando há Ponto ativo', () => {
		const result = derivePresence({ ...base, pathname: '/perfil' });
		expect(result.description).toBeNull();
	});

	test('rótulo do indicador nunca vaza a atividade quando Invisível', () => {
		const visivel = derivePresence({
			...base,
			activePonto: { boardTitle: 'Portal ONG' },
			pathname: '/projetos/123/quadro'
		});
		expect(presencaStatusLabel(visivel)).toBe('Trabalhando em Portal ONG');
		const invisivel = derivePresence({ ...base, preference: 'invisivel' });
		expect(presencaStatusLabel(invisivel)).toBe('Invisível');
		expect(presencaStatusLabel(visivel)).not.toContain('Companion');
	});

	test('Invisível esconde a atividade e não mostra Ponto nem rota', () => {
		const result = derivePresence({
			...base,
			preference: 'invisivel',
			activePonto: { boardTitle: 'Portal ONG' },
			pathname: '/projetos/123/quadro'
		});
		expect(result.state).toBe('invisible');
		expect(result.visible).toBe(false);
		expect(result.activity).toBeNull();
		expect(result.description).toBeNull();
	});
});

describe('parser do GET/PATCH /api/v1/usuarios/me/presenca', () => {
	test('lê estado válido do backend', () => {
		expect(parsePresenca({ estado: 'invisivel' })).toBe('invisivel');
		expect(parsePresenca({ estado: 'focado' })).toBe('focado');
	});

	test('descarta payload inválido', () => {
		expect(parsePresenca({ estado: 'dormindo' })).toBeNull();
		expect(parsePresenca(null)).toBeNull();
		expect(parsePresenca('online')).toBeNull();
	});
});
