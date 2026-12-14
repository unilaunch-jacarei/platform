import { expect, test } from 'bun:test';
import {
	lerValoresSenha,
	normalizarTema,
	parsePreferencias,
	preferenciasDoFormulario,
	preferenciasPadrao,
	TEMA_PADRAO,
	temaDoDocumento,
	validarSenha
} from './preferencias';

test('reconhece os três temas válidos', () => {
	expect(normalizarTema('light')).toBe('light');
	expect(normalizarTema('dark')).toBe('dark');
	expect(normalizarTema('system')).toBe('system');
});

test('cai no tema padrão quando o valor não é um tema conhecido', () => {
	expect(TEMA_PADRAO).toBe('dark');
	expect(normalizarTema('claro')).toBe('dark');
	expect(normalizarTema('')).toBe('dark');
	expect(normalizarTema(undefined)).toBe('dark');
	expect(normalizarTema(null)).toBe('dark');
	expect(normalizarTema(1)).toBe('dark');
	expect(normalizarTema({ tema: 'light' })).toBe('dark');
});

test('lê o envelope completo de preferências', () => {
	expect(
		parsePreferencias({
			tema: 'light',
			notificar_interacoes: false,
			notificar_badges: false,
			notificar_tarefas: true
		})
	).toEqual({
		tema: 'light',
		notificar_interacoes: false,
		notificar_badges: false,
		notificar_tarefas: true
	});
});

test('trata a ausência de linha como preferências padrão', () => {
	const padrao = preferenciasPadrao();

	expect(padrao).toEqual({
		tema: 'dark',
		notificar_interacoes: true,
		notificar_badges: true,
		notificar_tarefas: true
	});
	expect(parsePreferencias({})).toEqual(padrao);
	expect(parsePreferencias({ tema: 'light' })).toEqual({ ...padrao, tema: 'light' });
});

test('descarta campos com tipo errado e tema desconhecido', () => {
	expect(
		parsePreferencias({
			tema: 'neon',
			notificar_interacoes: 'sim',
			notificar_badges: 0,
			notificar_tarefas: null
		})
	).toEqual(preferenciasPadrao());
});

test('devolve nulo quando a resposta não é um objeto', () => {
	expect(parsePreferencias(null)).toBeNull();
	expect(parsePreferencias(undefined)).toBeNull();
	expect(parsePreferencias('texto')).toBeNull();
	expect(parsePreferencias([1, 2, 3])).toBeNull();
});

test('traduz o envelope para o tema do documento', () => {
	expect(temaDoDocumento({ tema: 'light' })).toBe('light');
	expect(temaDoDocumento({ tema: 'system' })).toBe('system');
	expect(temaDoDocumento({ tema: 'dark' })).toBe('dark');
	expect(temaDoDocumento(null)).toBe('dark');
	expect(temaDoDocumento({ tema: 'invalido' })).toBe('dark');
});

test('monta as preferências a partir do formulário, tratando checkbox ausente como desligado', () => {
	const tema = new FormData();
	tema.set('tema', 'light');
	tema.set('notificar_interacoes', 'true');
	tema.set('notificar_badges', 'false');
	tema.set('notificar_tarefas', 'true');
	expect(preferenciasDoFormulario(tema)).toEqual({
		tema: 'light',
		notificar_interacoes: true,
		notificar_badges: false,
		notificar_tarefas: true
	});

	const notificacoes = new FormData();
	notificacoes.set('tema', 'system');
	notificacoes.set('notificar_interacoes', 'on');
	expect(preferenciasDoFormulario(notificacoes)).toEqual({
		tema: 'system',
		notificar_interacoes: true,
		notificar_badges: false,
		notificar_tarefas: false
	});
});

test('normaliza o tema recebido do formulário', () => {
	const form = new FormData();
	form.set('tema', 'neon');
	expect(preferenciasDoFormulario(form).tema).toBe('dark');
});

test('valida a troca de senha no cliente', () => {
	expect(validarSenha({ senha_atual: '', senha_nova: '' })).toEqual({
		senha_atual: 'Informe sua senha atual.',
		senha_nova: 'A nova senha precisa ter pelo menos 8 caracteres.'
	});
	expect(validarSenha({ senha_atual: 'atual123', senha_nova: 'curta' })).toEqual({
		senha_nova: 'A nova senha precisa ter pelo menos 8 caracteres.'
	});
	expect(validarSenha({ senha_atual: 'mesma123', senha_nova: 'mesma123' })).toEqual({
		senha_nova: 'A nova senha precisa ser diferente da atual.'
	});
	expect(validarSenha({ senha_atual: 'atual123', senha_nova: 'novasenha' })).toEqual({});
});

test('lê os campos de senha do formulário sem apará-los', () => {
	const form = new FormData();
	form.set('senha_atual', ' atual ');
	form.set('senha_nova', 'nova senha');
	expect(lerValoresSenha(form)).toEqual({
		senha_atual: ' atual ',
		senha_nova: 'nova senha'
	});
});
