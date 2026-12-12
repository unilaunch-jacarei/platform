import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import {
	lerValoresSenha,
	parsePreferencias,
	preferenciasDoFormulario,
	validarSenha,
	type Preferencias
} from '#lib/preferencias.ts';
import { backendFetch } from '#lib/server/backend.ts';

const PREFERENCIAS = '/api/v1/usuarios/me/preferencias';
const SENHA = '/api/v1/usuarios/me/senha';

function requireToken(value: string | undefined): string {
	if (!value) redirect(303, '/login');
	return value;
}

async function lerPreferencias(token: string): Promise<Preferencias | null> {
	try {
		const resposta = await backendFetch(PREFERENCIAS, token);
		if (!resposta.ok) return null;
		return parsePreferencias(await resposta.json().catch(() => null));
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

async function salvarPreferencias(
	token: string,
	preferencias: Preferencias
): Promise<{ ok: true } | { ok: false; erro: string; status: number }> {
	try {
		const resposta = await backendFetch(PREFERENCIAS, token, {
			method: 'PUT',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify(preferencias)
		});
		if (resposta.ok) return { ok: true };
		return {
			ok: false,
			status: resposta.status,
			erro: await mensagemDoBackend(resposta, 'Não foi possível salvar suas preferências.')
		};
	} catch {
		return {
			ok: false,
			status: 503,
			erro: 'O serviço de preferências está indisponível. Tente novamente em instantes.'
		};
	}
}

export const load: PageServerLoad = async ({ locals }) => {
	const token = requireToken(locals.token);
	const preferencias = await lerPreferencias(token);

	return {
		email: locals.user?.email ?? '',
		preferencias,
		indisponivel: preferencias === null
	};
};

export const actions: Actions = {
	tema: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const preferencias = preferenciasDoFormulario(await request.formData());
		const salvo = await salvarPreferencias(token, preferencias);
		if (!salvo.ok) {
			return fail(salvo.status, {
				secao: 'tema',
				preferencias,
				erro: salvo.erro
			});
		}
		return {
			secao: 'tema',
			preferencias,
			tema: preferencias.tema,
			sucesso: 'Aparência salva.'
		};
	},

	notificacoes: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const preferencias = preferenciasDoFormulario(await request.formData());
		const salvo = await salvarPreferencias(token, preferencias);
		if (!salvo.ok) {
			return fail(salvo.status, {
				secao: 'notificacoes',
				preferencias,
				erro: salvo.erro
			});
		}
		return {
			secao: 'notificacoes',
			preferencias,
			sucesso: 'Preferências de notificação salvas.'
		};
	},

	senha: async ({ request, locals }) => {
		const token = requireToken(locals.token);
		const values = lerValoresSenha(await request.formData());
		const erros = validarSenha(values);
		if (Object.keys(erros).length) {
			return fail(400, { secao: 'senha', values, erros });
		}

		try {
			const resposta = await backendFetch(SENHA, token, {
				method: 'PUT',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify(values)
			});
			if (!resposta.ok) {
				return fail(resposta.status, {
					secao: 'senha',
					values,
					erro: await mensagemDoBackend(
						resposta,
						'Não foi possível alterar sua senha. Tente novamente.'
					)
				});
			}
			const corpo = (await resposta.json().catch(() => null)) as { mensagem?: unknown } | null;
			return {
				secao: 'senha',
				values: { senha_atual: '', senha_nova: '' },
				sucesso:
					typeof corpo?.mensagem === 'string'
						? corpo.mensagem
						: 'Senha alterada. Outras sessões seguem válidas até o token expirar.'
			};
		} catch {
			return fail(503, {
				secao: 'senha',
				values,
				erro: 'O serviço de segurança está indisponível. Tente novamente em instantes.'
			});
		}
	},

	recarregar: async ({ locals }) => {
		requireToken(locals.token);
		redirect(303, '/configuracoes');
	}
};
