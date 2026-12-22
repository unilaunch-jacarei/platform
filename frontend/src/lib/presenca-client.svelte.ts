/**
 * Leitura reativa da preferência de Presença no cliente (`localStorage`).
 *
 * O estado de Presença é global à aba: o seletor do rail e o do Currículo Vivo
 * leem a mesma chave. `useLocalPresenca` devolve uma leitura reativa sincronizada com
 * `localStorage` (Svelte 5) e escuta o evento `storage` para outras abas.
 *
 * Arquivo `.svelte.ts` porque usa runes (`$state`/`$effect`), que só funcionam
 * em módulos `.svelte.ts`/`.svelte` no Svelte 5.
 */

import { getPresenca, setPresenca, type PresencaPreference } from './presenca.ts';

export const PRESENCA_EVENT = 'unilaunch:presenca';

function notify(preference: PresencaPreference) {
	if (typeof window !== 'undefined') {
		window.dispatchEvent(new CustomEvent(PRESENCA_EVENT, { detail: preference }));
	}
}

/** Salva a preferência em localStorage e avisa os demais componentes da página. */
export function choosePresenca(preference: PresencaPreference): PresencaPreference {
	const saved = setPresenca(preference);
	notify(saved);
	return saved;
}

/** `$state` sincronizado com `localStorage` (SSR: "online"). */
export function useLocalPresenca(): () => PresencaPreference {
	let preference = $state<PresencaPreference>(getPresenca());

	$effect(() => {
		preference = getPresenca();
		const sync = () => {
			preference = getPresenca();
		};
		window.addEventListener(PRESENCA_EVENT, sync);
		window.addEventListener('storage', sync);
		return () => {
			window.removeEventListener(PRESENCA_EVENT, sync);
			window.removeEventListener('storage', sync);
		};
	});

	return () => preference;
}
