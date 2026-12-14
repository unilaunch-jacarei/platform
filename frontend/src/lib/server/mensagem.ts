export async function mensagemDoBackend(resposta: Response, fallback: string): Promise<string> {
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
