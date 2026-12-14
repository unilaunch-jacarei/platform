import { parseArea, parseTechnologies, type TaskArea, type TaskTechnology } from './boards.ts';

/** Lê o catálogo de áreas de interesse pelo BFF, sem derrubar o formulário em falha. */
export async function fetchInterestAreas(): Promise<TaskArea[]> {
	try {
		const response = await fetch('/api/boards/catalog/areas', {
			headers: { accept: 'application/json' }
		});
		if (!response.ok) return [];
		const payload: unknown = await response.json();
		if (!Array.isArray(payload)) return [];
		return payload.flatMap((item) => {
			const area = parseArea(item);
			return area ? [area] : [];
		});
	} catch {
		return [];
	}
}

/** Busca Tecnologias aprovadas no catálogo pelo nome normalizado. */
export async function searchTechnologies(query: string): Promise<TaskTechnology[]> {
	const term = query.trim();
	if (!term) return [];
	try {
		const response = await fetch(
			`/api/boards/catalog/technologies?q=${encodeURIComponent(term)}`,
			{ headers: { accept: 'application/json' } }
		);
		if (!response.ok) return [];
		return parseTechnologies(await response.json());
	} catch {
		return [];
	}
}
