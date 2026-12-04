import { expect, test } from 'bun:test';
import { boardProgress, parseBoard } from './boards';

test('calcula o progresso pelo status de todas as colunas', () => {
	const board = parseBoard({
		id: 'board',
		title: 'Projeto',
		columns: [
			{
				id: 'review',
				name: 'Revisão concluída',
				status: 'review',
				tasks: [{ id: 'task-1', column_id: 'review', title: 'Revisar' }]
			},
			{
				id: 'delivered',
				name: 'Entregue',
				status: 'done',
				tasks: [{ id: 'task-2', column_id: 'delivered', title: 'Entregar' }]
			},
			{
				id: 'published',
				name: 'Publicado',
				status: 'done',
				tasks: [{ id: 'task-3', column_id: 'published', title: 'Publicar' }]
			}
		]
	});

	expect(board && boardProgress(board.columns)).toBe(67);
});
