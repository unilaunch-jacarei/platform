import { fail, redirect } from '@sveltejs/kit';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import { backendError, UUID_PATTERN } from '#lib/server/errors.ts';
import { parseProjetoResumo, type ProjetoResumo } from '#lib/projeto.ts';
import {
	parseBoardCompanionTime,
	parseBoardPontoTime,
	parseCandidaturas,
	parseCandidates,
	type BoardCompanionTime,
	type BoardPontoTime,
	type Candidato,
	type Candidatura
} from '#lib/metricas.ts';
import {
	parseCandidatosBoard,
	parseVagasBoard,
	type Candidato as CandidatoVaga,
	type Vaga
} from '#lib/vagas.ts';

const HORA_PATTERN = /^([01]\d|2[0-3]):[0-5]\d$/;
const CONSTRAINT_TIPOS = ['dedicacao_exclusiva_horas_dia', 'horario_fixo', 'outra'] as const;

/** Mensagens genéricas da Contratação (quando o backend não manda uma própria). */
const CONTRATACAO_OVERRIDES = {
	401: 'Você não tem permissão para gerenciar a Contratação deste Projeto.',
	403: 'Você não tem permissão para gerenciar a Contratação deste Projeto.',
	404: 'Este registro não existe mais.'
};

function emptyData(userId: string, notFound: boolean, unavailable: boolean) {
	return {
		projeto: null as ProjetoResumo | null,
		companionTime: null as BoardCompanionTime | null,
		pontoTime: null as BoardPontoTime | null,
		candidaturas: [] as Candidatura[],
		candidatos: [] as Candidato[],
		candidaturasAvailable: false,
		vagas: [] as Vaga[],
		vagasDisponiveis: false,
		candidatosVagas: [] as CandidatoVaga[],
		userId,
		notFound,
		unavailable
	};
}

export const load: PageServerLoad = async ({ locals, params }) => {
	if (!locals.token || !locals.user) redirect(303, '/login');

	if (!UUID_PATTERN.test(params.id)) {
		return emptyData(locals.user.id, true, false);
	}

	try {
		const [
			boardResponse,
			companionResponse,
			pontoResponse,
			candidaturasResponse,
			candidatosResponse
		] = await Promise.all([
			backendFetch(`/api/v1/boards/${params.id}`, locals.token),
			backendFetch(`/api/v1/boards/${params.id}/companion-time`, locals.token).catch(() => null),
			backendFetch(`/api/v1/ponto/boards/${params.id}/ponto-time`, locals.token).catch(() => null),
			backendFetch(`/api/v1/contratacao/boards/${params.id}/candidaturas`, locals.token).catch(
				() => null
			),
			backendFetch(`/api/v1/contratacao/boards/${params.id}/candidatos`, locals.token).catch(
				() => null
			)
		]);

		if (boardResponse.status === 404 || boardResponse.status === 403) {
			return emptyData(locals.user.id, true, false);
		}
		if (!boardResponse.ok) {
			return emptyData(locals.user.id, false, true);
		}

		const projeto = parseProjetoResumo(await boardResponse.json().catch(() => null));
		if (!projeto) {
			return emptyData(locals.user.id, false, true);
		}

		// Vagas da Contratação: Gerente (owner/admin) gerencia; membro+ lê; Cliente/viewer
		// recebe 403 e a seção de Contratação simplesmente não é exibida.
		const vagasResponse = await backendFetch(
			`/api/v1/contratacao/boards/${params.id}/vagas`,
			locals.token
		).catch(() => null);

		const companionTime =
			companionResponse?.ok === true
				? parseBoardCompanionTime(await companionResponse.json().catch(() => null))
				: null;
		// Ponto é registrado por Projeto e mostrado à parte do Companion (ADR 0001).
		const pontoTime =
			pontoResponse?.ok === true
				? parseBoardPontoTime(await pontoResponse.json().catch(() => null))
				: null;
		// Candidaturas só aparecem quando há listagem (membro+); Cliente/viewer
		// recebe 403 e o funil simplesmente não é exibido.
		const candidaturas =
			candidaturasResponse?.ok === true
				? parseCandidaturas(await candidaturasResponse.json().catch(() => null))
				: [];
		const candidatos =
			candidatosResponse?.ok === true
				? parseCandidates(await candidatosResponse.json().catch(() => null))
				: [];
		const candidatosVagas =
			candidatosResponse?.ok === true
				? parseCandidatosBoard(await candidatosResponse.json().catch(() => null))
				: [];
		const vagas =
			vagasResponse?.ok === true ? parseVagasBoard(await vagasResponse.json().catch(() => null)) : [];

		return {
			projeto,
			companionTime,
			pontoTime,
			candidaturas,
			candidatos,
			candidaturasAvailable: candidaturasResponse?.ok === true,
			vagas,
			vagasDisponiveis: vagasResponse?.ok === true,
			candidatosVagas,
			userId: locals.user.id,
			unavailable: false,
			notFound: false
		};
	} catch {
		return emptyData(locals.user.id, false, true);
	}
};

type ConstraintInput = {
	tipo: (typeof CONSTRAINT_TIPOS)[number];
	descricao: string | null;
	horas_por_dia: number | null;
	horario_inicio: string | null;
	horario_fim: string | null;
	dias_semana: string | null;
};

/** Lê a Constraint do formulário (só o que foi preenchido vira payload). */
function constraintFromForm(
	formData: FormData
): { error: string; value: null } | { error: null; value: ConstraintInput | null } {
	const rawTipo = String(formData.get('constraint_tipo') ?? 'outra');
	const tipo = CONSTRAINT_TIPOS.includes(rawTipo as (typeof CONSTRAINT_TIPOS)[number])
		? (rawTipo as (typeof CONSTRAINT_TIPOS)[number])
		: 'outra';
	const descricao = String(formData.get('constraint_descricao') ?? '').trim();
	const horasRaw = String(formData.get('constraint_horas') ?? '').trim();
	const inicio = String(formData.get('constraint_inicio') ?? '').trim();
	const fim = String(formData.get('constraint_fim') ?? '').trim();
	const dias = String(formData.get('constraint_dias') ?? '').trim();

	const horas = horasRaw ? Number(horasRaw) : null;
	if (horas !== null && (!Number.isInteger(horas) || horas < 1 || horas > 24)) {
		return { error: 'Informe as horas por dia entre 1 e 24.', value: null };
	}
	if (inicio && !HORA_PATTERN.test(inicio)) return { error: 'Horário inicial deve ser HH:MM.', value: null };
	if (fim && !HORA_PATTERN.test(fim)) return { error: 'Horário final deve ser HH:MM.', value: null };
	if ((inicio && !fim) || (!inicio && fim)) {
		return { error: 'Informe horário inicial e final juntos.', value: null };
	}
	if (inicio && fim && inicio >= fim) {
		return { error: 'O horário final deve ser posterior ao inicial.', value: null };
	}
	if (tipo === 'dedicacao_exclusiva_horas_dia' && !horas && !descricao) {
		return {
			error: 'Informe as horas por dia (ou uma descrição) da dedicação exclusiva.',
			value: null
		};
	}
	if (tipo === 'horario_fixo' && (!inicio || !fim) && !descricao) {
		return { error: 'Informe o horário fixo (início e fim) ou uma descrição.', value: null };
	}

	const hasAny = Boolean(descricao || horas || inicio || fim || dias);
	if (!hasAny) return { error: null, value: null };
	return {
		error: null,
		value: {
			tipo,
			descricao: descricao || null,
			horas_por_dia: horas,
			horario_inicio: inicio || null,
			horario_fim: fim || null,
			dias_semana: dias || null
		}
	};
}

/** Ação do Time do Projeto (rail direito): seguir/deixar de seguir um Membro do Projeto. */
async function seguirMembro(
	locals: App.Locals,
	id: FormDataEntryValue | null,
	deixarDeSeguir: boolean
) {
	if (!locals.token) redirect(303, '/login');
	const usuarioId = String(id ?? '').trim();
	if (!UUID_PATTERN.test(usuarioId)) return fail(400, { error: 'Participante inválido.' });
	if (usuarioId === locals.user?.id) {
		return fail(422, { error: 'Você não pode seguir a si mesmo.' });
	}
	try {
		const response = await backendFetch(`/api/v1/usuarios/${usuarioId}/seguir`, locals.token, {
			method: deixarDeSeguir ? 'DELETE' : 'POST'
		});
		if (!response.ok) {
			return fail(response.status, {
				error: await backendError(
					response,
					deixarDeSeguir
						? 'Não foi possível deixar de seguir agora.'
						: 'Não foi possível seguir agora.'
				)
			});
		}
	} catch {
		return fail(503, { error: 'Não foi possível atualizar a Conexão agora. Tente novamente.' });
	}
	return { message: deixarDeSeguir ? 'Você deixou de seguir.' : 'Agora você segue esta pessoa.' };
}

export const actions: Actions = {
	create_vaga: async ({ request, locals, params }) => {
		if (!locals.token) redirect(303, '/login');
		if (!UUID_PATTERN.test(params.id)) return fail(400, { error: 'Projeto inválido.' });

		const formData = await request.formData();
		const titulo = String(formData.get('titulo') ?? '').trim();
		const descricao = String(formData.get('descricao') ?? '').trim();
		const desafio = String(formData.get('desafio') ?? '').trim();
		const quantidadeRaw = String(formData.get('quantidade_pessoas') ?? '1').trim();
		const pagamentoRaw = String(formData.get('pagamento_por_hora') ?? '0').trim();
		const prazoRaw = String(formData.get('prazo_dias') ?? '').trim();

		if (!titulo) return fail(400, { error: 'Informe um título para a Vaga.' });
		if (titulo.length > 255) {
			return fail(400, { error: 'O título pode ter no máximo 255 caracteres.' });
		}
		const quantidade = Number(quantidadeRaw || '1');
		if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 999) {
			return fail(400, { error: 'Quantidade de pessoas deve ser um inteiro entre 1 e 999.' });
		}
		const pagamento = Number(pagamentoRaw || '0');
		if (!Number.isFinite(pagamento) || pagamento < 0) {
			return fail(400, { error: 'Pagamento por hora inválido.' });
		}
		const prazo = prazoRaw ? Number(prazoRaw) : null;
		if (prazo !== null && (!Number.isInteger(prazo) || prazo < 1 || prazo > 3650)) {
			return fail(400, { error: 'Prazo deve ser um número de dias entre 1 e 3650.' });
		}

		const constraint = constraintFromForm(formData);
		if (constraint.error) return fail(400, { error: constraint.error });

		try {
			const response = await backendFetch(`/api/v1/contratacao/boards/${params.id}/vagas`, locals.token, {
				method: 'POST',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({
					titulo,
					descricao: descricao || null,
					desafio: desafio || null,
					quantidade_pessoas: quantidade,
					pagamento_por_hora: Math.round(pagamento),
					prazo_dias: prazo,
					constraint: constraint.value
				})
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível publicar a Vaga.', CONTRATACAO_OVERRIDES)
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível publicar a Vaga agora. Tente novamente.'
			});
		}

		return { message: 'Vaga publicada.', success: true };
	},

	update_vaga: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const vagaId = String(formData.get('vaga_id') ?? '');
		const titulo = String(formData.get('titulo') ?? '').trim();
		const descricao = String(formData.get('descricao') ?? '').trim();
		const desafio = String(formData.get('desafio') ?? '').trim();
		const quantidadeRaw = String(formData.get('quantidade_pessoas') ?? '1').trim();
		const pagamentoRaw = String(formData.get('pagamento_por_hora') ?? '0').trim();
		const prazoRaw = String(formData.get('prazo_dias') ?? '').trim();

		if (!UUID_PATTERN.test(vagaId)) return fail(400, { error: 'Vaga inválida.' });
		if (!titulo) return fail(400, { error: 'Informe um título para a Vaga.', vagaId });
		const quantidade = Number(quantidadeRaw || '1');
		if (!Number.isInteger(quantidade) || quantidade < 1 || quantidade > 999) {
			return fail(400, {
				error: 'Quantidade de pessoas deve ser um inteiro entre 1 e 999.',
				vagaId
			});
		}
		const pagamento = Number(pagamentoRaw || '0');
		if (!Number.isFinite(pagamento) || pagamento < 0) {
			return fail(400, { error: 'Pagamento por hora inválido.', vagaId });
		}
		const prazo = prazoRaw ? Number(prazoRaw) : null;
		if (prazo !== null && (!Number.isInteger(prazo) || prazo < 1 || prazo > 3650)) {
			return fail(400, { error: 'Prazo deve ser um número de dias entre 1 e 3650.', vagaId });
		}

		try {
			const response = await backendFetch(`/api/v1/contratacao/vagas/${vagaId}`, locals.token, {
				method: 'PATCH',
				headers: { 'content-type': 'application/json' },
				body: JSON.stringify({
					titulo,
					descricao: descricao || null,
					desafio: desafio || null,
					quantidade_pessoas: quantidade,
					pagamento_por_hora: Math.round(pagamento),
					prazo_dias: prazo
				})
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível atualizar a Vaga.', CONTRATACAO_OVERRIDES),
					vagaId
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível atualizar a Vaga agora. Tente novamente.',
				vagaId
			});
		}

		return { message: 'Vaga atualizada.', success: true, vagaId };
	},

	delete_vaga: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const vagaId = String(formData.get('vaga_id') ?? '');
		if (!UUID_PATTERN.test(vagaId)) return fail(400, { error: 'Vaga inválida.' });

		try {
			const response = await backendFetch(`/api/v1/contratacao/vagas/${vagaId}`, locals.token, {
				method: 'DELETE'
			});
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível remover a Vaga.', CONTRATACAO_OVERRIDES),
					vagaId
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível remover a Vaga agora. Tente novamente.',
				vagaId
			});
		}

		return { message: 'Vaga removida.', success: true, deletedVagaId: vagaId };
	},

	add_constraint: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const vagaId = String(formData.get('vaga_id') ?? '');
		if (!UUID_PATTERN.test(vagaId)) return fail(400, { error: 'Vaga inválida.' });

		const constraint = constraintFromForm(formData);
		if (constraint.error) return fail(400, { error: constraint.error, vagaId });
		if (!constraint.value) return fail(400, { error: 'Informe a Constraint da Vaga.', vagaId });

		try {
			const response = await backendFetch(
				`/api/v1/contratacao/vagas/${vagaId}/constraint`,
				locals.token,
				{
					method: 'POST',
					headers: { 'content-type': 'application/json' },
					body: JSON.stringify(constraint.value)
				}
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível adicionar a Constraint.', CONTRATACAO_OVERRIDES),
					vagaId
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível adicionar a Constraint agora. Tente novamente.',
				vagaId
			});
		}

		return { message: 'Constraint adicionada.', success: true, vagaId };
	},

	delete_constraint: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const constraintId = String(formData.get('constraint_id') ?? '');
		if (!UUID_PATTERN.test(constraintId)) {
			return fail(400, { error: 'Constraint inválida.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/contratacao/constraints/${constraintId}`,
				locals.token,
				{ method: 'DELETE' }
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível remover a Constraint.', CONTRATACAO_OVERRIDES)
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível remover a Constraint agora. Tente novamente.'
			});
		}

		return { message: 'Constraint removida.', success: true };
	},

	selecionar_candidatura: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const candidaturaId = String(formData.get('candidatura_id') ?? '');
		if (!UUID_PATTERN.test(candidaturaId)) {
			return fail(400, { error: 'Candidatura inválida.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/contratacao/candidaturas/${candidaturaId}/selecionar`,
				locals.token,
				{ method: 'POST', headers: { 'content-type': 'application/json' } }
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível selecionar o candidato.', CONTRATACAO_OVERRIDES)
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível selecionar o candidato agora. Tente novamente.'
			});
		}

		return { message: 'Candidato selecionado e adicionado como Membro do Projeto.', success: true };
	},

	rejeitar_candidatura: async ({ request, locals }) => {
		if (!locals.token) redirect(303, '/login');
		const formData = await request.formData();
		const candidaturaId = String(formData.get('candidatura_id') ?? '');
		if (!UUID_PATTERN.test(candidaturaId)) {
			return fail(400, { error: 'Candidatura inválida.' });
		}

		try {
			const response = await backendFetch(
				`/api/v1/contratacao/candidaturas/${candidaturaId}/rejeitar`,
				locals.token,
				{ method: 'POST', headers: { 'content-type': 'application/json' } }
			);
			if (!response.ok) {
				return fail(response.status, {
					error: await backendError(response, 'Não foi possível rejeitar a Candidatura.', CONTRATACAO_OVERRIDES)
				});
			}
		} catch {
			return fail(503, {
				error: 'Não foi possível rejeitar a Candidatura agora. Tente novamente.'
			});
		}

		return { message: 'Candidatura rejeitada.', success: true };
	},

	seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguirMembro(locals, formData.get('usuario_id'), false);
	},

	deixar_de_seguir: async ({ request, locals }) => {
		const formData = await request.formData();
		return seguirMembro(locals, formData.get('usuario_id'), true);
	}
};
