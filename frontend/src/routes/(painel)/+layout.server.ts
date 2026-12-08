import { redirect } from '@sveltejs/kit';
import { boardProgress, parseBoard } from '#lib/boards.ts';
import { backendFetch } from '#lib/server/backend.ts';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = async ({ locals }) => {
	if (!locals.token) redirect(303, '/login');
	try {
		const resposta = await backendFetch('/api/v1/boards', locals.token);
		if (!resposta.ok) return { projetos: null };
		const dados: unknown = await resposta.json();
		if (!Array.isArray(dados)) return { projetos: null };
		const projetos = dados.flatMap((item) => {
			const quadro = parseBoard(item);
			if (!quadro) return [];
			return [{
				id: quadro.id,
				titulo: quadro.title,
				descricao: quadro.description,
				tarefas: quadro.columns.reduce((total, coluna) => total + coluna.tasks.length, 0),
				finalizadas: quadro.columns.reduce((total, coluna) =>
					total + (coluna.status === 'done' ? coluna.tasks.length : 0), 0),
				progresso: boardProgress(quadro.columns)
			}];
		});
		return { projetos };
	} catch {
		return { projetos: null };
	}
};
