import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ url }) => ({
	projetoSelecionado: url.searchParams.get('projeto') ?? null
});
