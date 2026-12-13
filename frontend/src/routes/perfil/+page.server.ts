import { INTERNAL_SECRET } from '$app/env/private';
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
import {
	lerValoresPerfil,
	MAX_IMAGEM_BYTES,
	parsePerfil,
	payloadPerfil,
	validarPerfil
} from '#lib/perfil.ts';
import { backendFetch } from '#lib/server/backend.ts';
import { clientIpHeaders } from '#lib/server/client-ip.ts';
import { mensagemDoBackend } from '#lib/server/mensagem.ts';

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

	imagem: async ({ request, locals, getClientAddress }) => {
		const token = requireToken(locals.token);
		const form = await request.formData();
		const arquivo = form.get('imagem');
		if (!(arquivo instanceof File) || arquivo.size === 0) {
			return fail(400, { erroImagem: 'Escolha uma imagem para enviar.' });
		}
		if (arquivo.size > MAX_IMAGEM_BYTES) {
			return fail(413, { erroImagem: 'A imagem deve ter no máximo 2 MB.' });
		}

		const enviado = new FormData();
		enviado.set('file', arquivo, arquivo.name || 'foto');
		try {
			const resposta = await backendFetch('/api/v1/usuarios/me/imagem', token, {
				method: 'POST',
				headers: clientIpHeaders(getClientAddress(), INTERNAL_SECRET),
				body: enviado
			});
			if (!resposta.ok) {
				return fail(resposta.status, {
					erroImagem: await mensagemDoBackend(resposta, 'Não foi possível enviar sua foto.')
				});
			}
			return { sucessoImagem: 'Foto atualizada.' };
		} catch {
			return fail(503, {
				erroImagem: 'O serviço do Perfil está indisponível. Tente novamente em instantes.'
			});
		}
	},

	removerImagem: async ({ locals, getClientAddress }) => {
		const token = requireToken(locals.token);
		try {
			const resposta = await backendFetch('/api/v1/usuarios/me/imagem', token, {
				method: 'DELETE',
				headers: clientIpHeaders(getClientAddress(), INTERNAL_SECRET)
			});
			if (!resposta.ok) {
				return fail(resposta.status, {
					erroImagem: await mensagemDoBackend(resposta, 'Não foi possível remover sua foto.')
				});
			}
			return { sucessoImagem: 'Foto removida. Sua identidade voltou a usar a inicial do nome.' };
		} catch {
			return fail(503, {
				erroImagem: 'O serviço do Perfil está indisponível. Tente novamente em instantes.'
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
