import { describe, expect, test } from 'bun:test';
import {
	applyMention,
	filterMentionOptions,
	mentionQuery,
	type MentionOption
} from './task-mentions';

const OPTIONS: MentionOption[] = [
	{ id: 'ana', name: 'Ana' },
	{ id: 'ana-paula', name: 'Ana Paula' },
	{ id: 'otavio', name: 'Otávio Abreu' }
];

describe('mentionQuery', () => {
	test('encontra o trecho digitado depois do arroba', () => {
		expect(mentionQuery('Oi @An', 6)).toEqual({ start: 3, query: 'An' });
	});

	test('devolve consulta vazia logo depois de digitar o arroba', () => {
		expect(mentionQuery('Oi @', 4)).toEqual({ start: 3, query: '' });
		expect(mentionQuery('@', 1)).toEqual({ start: 0, query: '' });
	});

	test('ignora o que vem depois do cursor', () => {
		expect(mentionQuery('Oi @Ana, tudo bem?', 7)).toEqual({ start: 3, query: 'Ana' });
	});

	test('não abre autocomplete em e-mail nem no meio de palavra', () => {
		expect(mentionQuery('ana@example.com', 15)).toBeNull();
		expect(mentionQuery('texto@Ana', 9)).toBeNull();
	});

	test('não abre autocomplete depois de quebra de linha', () => {
		expect(mentionQuery('@Ana\noutra linha', 17)).toBeNull();
	});

	test('devolve null quando não há arroba antes do cursor', () => {
		expect(mentionQuery('sem menção', 10)).toBeNull();
		expect(mentionQuery('', 0)).toBeNull();
	});
});

describe('filterMentionOptions', () => {
	test('sem consulta lista todos os membros', () => {
		expect(filterMentionOptions(OPTIONS, '').map((option) => option.id)).toEqual([
			'ana',
			'ana-paula',
			'otavio'
		]);
	});

	test('filtra sem diferenciar maiúsculas nem acentos', () => {
		expect(filterMentionOptions(OPTIONS, 'ana p').map((option) => option.id)).toEqual([
			'ana-paula'
		]);
		expect(filterMentionOptions(OPTIONS, 'otavio').map((option) => option.id)).toEqual(['otavio']);
	});

	test('não lista quem não casa com a consulta', () => {
		expect(filterMentionOptions(OPTIONS, 'carla')).toEqual([]);
	});
});

describe('applyMention', () => {
	test('troca o trecho digitado pelo nome e deixa o cursor pronto para continuar', () => {
		const result = applyMention('Oi @An', 3, 6, 'Ana Paula');

		expect(result.text).toBe('Oi @Ana Paula ');
		expect(result.caret).toBe('Oi @Ana Paula '.length);
	});

	test('preserva o texto ao redor da menção', () => {
		const result = applyMention('Oi @An, tudo bem?', 3, 6, 'Ana');

		expect(result.text).toBe('Oi @Ana, tudo bem?');
		expect(result.caret).toBe(7);
	});
});
