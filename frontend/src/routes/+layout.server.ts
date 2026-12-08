import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals, cookies }) => ({
	temaClaro: cookies.get('tema') === 'claro',
	user: locals.user ?? null,
	userId: locals.user?.id ?? null
});
