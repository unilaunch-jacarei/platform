import { expect, test } from 'bun:test';
import {
	legacyAcompanhamentoTarget,
	legacyBoardId,
	normalizeAcompanhamentoPath
} from './legacy-routes';

const BOARD_ID = '0f6b4f2c-3c1e-4a7d-9e5b-2f1a6c8d7e90';

test('/acompanhamento e variantes são reconhecidas como a rota legada', () => {
	expect(normalizeAcompanhamentoPath('/acompanhamento')).toBe('/acompanhamento');
	expect(normalizeAcompanhamentoPath('/acompanhamento/')).toBe('/acompanhamento');
	expect(normalizeAcompanhamentoPath('/Acompanhamento')).toBe('/acompanhamento');
	expect(normalizeAcompanhamentoPath('/acompanhamentos')).toBe('/acompanhamento');
	expect(normalizeAcompanhamentoPath('/acompanhamento/')).not.toBeNull();
});

test('outras rotas não são confundidas com a rota legada', () => {
	expect(normalizeAcompanhamentoPath('/')).toBeNull();
	expect(normalizeAcompanhamentoPath('/projetos')).toBeNull();
	expect(normalizeAcompanhamentoPath('/projetos/abc')).toBeNull();
	expect(normalizeAcompanhamentoPath('/acompanhamento/extra')).toBeNull();
	expect(normalizeAcompanhamentoPath('/auditoria/evidencias')).toBeNull();
});

test('o destino do ?board= é a seção Métricas do Projeto', () => {
	expect(legacyBoardId(new URLSearchParams({ board: BOARD_ID }))).toBe(BOARD_ID);
	expect(legacyBoardId(new URLSearchParams({ board: 'nao-e-uuid' }))).toBeNull();
	expect(legacyBoardId(new URLSearchParams())).toBeNull();

	expect(legacyAcompanhamentoTarget(BOARD_ID)).toBe(`/projetos/${BOARD_ID}/metricas`);
	expect(legacyAcompanhamentoTarget(null)).toBeNull();
	expect(legacyAcompanhamentoTarget('')).toBeNull();
	expect(legacyAcompanhamentoTarget('nao-e-uuid')).toBeNull();
});
