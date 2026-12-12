import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { parseBadgeOverview } from '#lib/badges.ts';
import {
	intervaloDoPeriodo,
	parseActiveSession,
	parseHoursSummary,
	parsePeriodo,
	parseProjetos,
	parseSessionPage,
	type PeriodoPreset
} from '#lib/hours.ts';
import { lerValoresPerfil, parsePerfil, payloadPerfil, validarPerfil } from '#lib/perfil.ts';
import { backendFetch } from '#lib/server/backend.ts';

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const LIMITE_SESSOES = 20;

function requireToken(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

function projetoDaUrl(value: string | null): string | null {
	return value && UUID_PATTERN.test(value) ? value : null;
}

function parametrosHoras(periodo: PeriodoPreset, projeto: string | null): string {
	const parametros = new URLSearchParams();
	const intervalo = intervaloDoPeriodo(periodo);
	if (intervalo) {
		parametros.set('inicio', intervalo.inicio);
		parametros.set('fim', intervalo.fim);
	}
	if (projeto) parametros.set('projeto', projeto);
	const query = parametros.toString();
	return query ? `?${query}` : '';
}

async function jsonOuNulo(path: string, token: string): Promise<unknown | null> {
	try {
		const resposta = await backendFetch(path, token);
		if (!resposta.ok) return null;
		return await resposta.json().catch(() => null);
	} catch {
		return null;
	}
}

async function mensagemDoBackend(resposta: Response, fallback: string): Promise<string> {
	try {
		const corpo = (await resposta.json()) as { error?: unknown; detail?: unknown };
		if (typeof corpo.error === 'string') return corpo.error;
		if (typeof corpo.detail === 'string') return corpo.detail;
		if (Array.isArray(corpo.detail)) {
			const mensagens = corpo.detail.flatMap((item) => {
				if (item && typeof item === 'object' && 'msg' in item) {
					const msg = (item as { msg?: unknown }).msg;
					return typeof msg === 'string' ? [msg] : [];
				}
				return [];
			});
			if (mensagens.length) return mensagens.join(' ');
		}
	} catch {
		/* A resposta pode não conter JSON. */
	}
	return fallback;
}

export const load: PageServerLoad = async ({ locals, url }) => {
	const token = requireToken(locals.token);
	const periodo = parsePeriodo(url.searchParams.get('periodo'));
	const projeto = projetoDaUrl(url.searchParams.get('projeto'));
	const filtro = parametrosHoras(periodo, projeto);

	const [perfilPayload, resumoPayload, sessoesPayload, ativaPayload, projetosPayload, badgesPayload] =
		await Promise.all([
			jsonOuNulo('/api/v1/usuarios/me/perfil', token),
			jsonOuNulo(`/api/v1/companion/hours/resumo${filtro}`, token),
			jsonOuNulo(`/api/v1/companion/sessions?limit=${LIMITE_SESSOES}${filtro ? `&${filtro.slice(1)}` : ''}`, token),
			jsonOuNulo('/api/v1/companion/sessions/active', token),
			jsonOuNulo('/api/v1/companion/projects', token),
			jsonOuNulo('/api/v1/badges/me/progresso', token)
		]);

	const perfil = parsePerfil(perfilPayload);
	const resumo = parseHoursSummary(resumoPayload);
	const sessoes = parseSessionPage(sessoesPayload);
	const conquistas = parseBadgeOverview(badgesPayload);

	return {
		perfil,
		perfilIndisponivel: perfil === null,
		resumo,
		resumoIndisponivel: resumo === null,
		sessoes,
		sessoesIndisponiveis: sessoes === null,
		sessaoAtiva: parseActiveSession(ativaPayload),
		projetos: parseProjetos(projetosPayload),
		conquistas,
		conquistasIndisponiveis: conquistas === null,
		filtros: { periodo, projeto }
	};
};

export const actions: Actions = {
	salvar: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const values = lerValoresPerfil(await request.formData());
		const erros = validarPerfil(values);
		if (Object.keys(erros).length) {
			return fail(400, { values, erros });
		}

		try {
			const resposta = await backendFetch('/api/v1/usuarios/me/perfil', token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify(payloadPerfil(values))
			});
			if (!resposta.ok) {
				return fail(resposta.status, {
					values,
					erro: await mensagemDoBackend(resposta, 'Não foi possível salvar seu Perfil.')
				});
			}
			return {
				sucesso: 'Perfil atualizado.',
				values: { ...values, nome: values.nome.trim(), bio: values.bio.trim() }
			};
		} catch {
			return fail(503, {
				values,
				erro: 'O serviço do Perfil está indisponível. Tente novamente em instantes.'
			});
		}
	},

	mais: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const form = await request.formData();
		const cursor = String(form.get('cursor') ?? '').trim();
		const periodo = parsePeriodo(form.get('periodo'));
		const projeto = projetoDaUrl(String(form.get('projeto') ?? '') || null);
		if (!cursor) {
			return fail(400, { erro: 'Não foi possível carregar mais sessões.' });
		}

		const filtro = parametrosHoras(periodo, projeto);
		const separador = filtro ? '&' : '';
		let payload: unknown | null = null;
		try {
			const resposta = await backendFetch(
				`/api/v1/companion/sessions?limit=${LIMITE_SESSOES}&cursor=${encodeURIComponent(cursor)}${separador}${filtro.slice(1)}`,
				token
			);
			if (resposta.ok) payload = await resposta.json().catch(() => null);
		} catch {
			payload = null;
		}

		const pagina = parseSessionPage(payload);
		if (!pagina) {
			return fail(503, { erro: 'Não foi possível carregar mais sessões. Tente novamente.' });
		}

		return {
			itens: pagina.items,
			proximoCursor: pagina.next_cursor,
			temMais: pagina.has_more
		};
	}
};
