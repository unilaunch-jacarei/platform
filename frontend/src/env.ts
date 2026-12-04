import { defineEnvVars } from '@sveltejs/kit/env';

// Variáveis opcionais: o código aplica fallback para BACKEND_URL e trata
// INTERNAL_SECRET ausente como "sem cabeçalho de IP interno", como antes.
export const variables = defineEnvVars({
	INTERNAL_SECRET: { schema: (input) => input },
	BACKEND_URL: { schema: (input) => input }
});
