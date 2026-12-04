import { fail } from '@sveltejs/kit';
import { INTERNAL_SECRET } from '$app/env/private';
import type { Actions, PageServerLoad } from './$types';
import { backendFetch } from '#lib/server/backend.ts';
import type { LeadFormValues } from '#lib/lead-form.ts';
import { buildLeadForwardHeaders, buildLeadPayload, getBackendError, getLeadErrorStatus, normalizeLeadSource, readLeadForm, validateLeadForm } from '#lib/server/lead-capture.ts';

export const load: PageServerLoad = async ({ url, request, getClientAddress }) => {
	const source = normalizeLeadSource(url.searchParams.get('o'));

	try {
		const response = await backendFetch(`/api/v1/public/leads/views?o=${encodeURIComponent(source)}`, {
			method: 'POST',
			headers: {
				'Idempotency-Key': crypto.randomUUID(),
				...buildLeadForwardHeaders(request, getClientAddress(), INTERNAL_SECRET ?? '')
			}
		});
		if (!response.ok) console.warn('lead_view_tracking_failed', response.status);
	} catch {
		// A tracking failure must not block the public form.
	}

	return { source };
};

export const actions: Actions = {
	default: async ({ request, url, getClientAddress }) => {
		const values: LeadFormValues = readLeadForm(await request.formData());

		if (validateLeadForm(values)) {
			return fail(400, {
				error: 'Preencha os campos obrigatórios e aceite a política de privacidade.',
				values
			});
		}

		try {
			const source = normalizeLeadSource(url.searchParams.get('o'));
			const response = await backendFetch(`/api/v1/public/leads?o=${encodeURIComponent(source)}`, {
				method: 'POST',
				headers: {
					'content-type': 'application/json',
					...buildLeadForwardHeaders(request, getClientAddress(), INTERNAL_SECRET ?? '')
				},
				body: JSON.stringify(buildLeadPayload(values))
			});

			if (!response.ok) {
				const errorData = await response.json().catch(() => ({}));
				return fail(getLeadErrorStatus(response.status), {
					error: getBackendError(errorData) || 'Não foi possível enviar seus dados.',
					values
				});
			}

			return { success: true };
		} catch {
			return fail(503, { error: 'Serviço indisponível no momento.', values });
		}
	}
};
