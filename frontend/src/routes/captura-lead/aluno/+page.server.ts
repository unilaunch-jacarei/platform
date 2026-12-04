import { fail } from '@sveltejs/kit';
import { INTERNAL_SECRET } from '$app/env/private';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import type { InterestAreaOption, StudentLeadFormValues } from '#lib/lead-form.ts';
import { buildLeadForwardHeaders, buildStudentLeadPayload, getBackendError, getLeadErrorStatus, normalizeLeadSource, readStudentLeadForm, validateStudentLeadForm } from '#lib/server/lead-capture.ts';

export const load: PageServerLoad = async ({ url, request, getClientAddress }) => {
	const source = normalizeLeadSource(url.searchParams.get('o'));
	const forwardedHeaders = buildLeadForwardHeaders(request, getClientAddress(), INTERNAL_SECRET ?? '');

	const [tracking, catalog] = await Promise.allSettled([
		backendFetch(`/api/v1/public/leads/views?o=${encodeURIComponent(source)}`, {
			method: 'POST',
			headers: {
				'Idempotency-Key': crypto.randomUUID(),
				...forwardedHeaders
			}
		}),
		backendFetch('/api/v1/public/leads/catalog/interest-areas', { headers: forwardedHeaders })
	]);
	void tracking;

	if (catalog.status === 'fulfilled' && catalog.value.ok) {
		const body: unknown = await catalog.value.json().catch(() => []);
		const interestAreas = Array.isArray(body) ? body as InterestAreaOption[] : [];
		return { source, interestAreas, catalogError: '' };
	}
	return {
		source,
		interestAreas: [] as InterestAreaOption[],
		catalogError: 'Não foi possível carregar as áreas de interesse. Tente novamente mais tarde.'
	};
};

export const actions: Actions = {
	default: async ({ request, url, getClientAddress }) => {
		const values: StudentLeadFormValues = readStudentLeadForm(await request.formData());
		if (validateStudentLeadForm(values)) {
			return fail(400, { error: 'Preencha os campos obrigatórios e aceite a política de privacidade.', values });
		}

		try {
			const source = normalizeLeadSource(url.searchParams.get('o'));
			const response = await backendFetch(`/api/v1/public/leads/students?o=${encodeURIComponent(source)}`, {
				method: 'POST',
				headers: {
					'content-type': 'application/json',
					...buildLeadForwardHeaders(request, getClientAddress(), INTERNAL_SECRET ?? '')
				},
				body: JSON.stringify(buildStudentLeadPayload(values))
			});

			if (!response.ok) {
				const errorData = await response.json().catch(() => ({}));
				return fail(getLeadErrorStatus(response.status), { error: getBackendError(errorData) || 'Não foi possível enviar seus dados.', values });
			}

			return { success: true };
		} catch {
			return fail(503, { error: 'Serviço indisponível no momento.', values });
		}
	}
};
