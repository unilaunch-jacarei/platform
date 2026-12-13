const SAO_PAULO = 'America/Sao_Paulo';

export type PartesDaDuracao = { horas: number; minutos: number };

export function partesDaDuracao(totalSeconds: number): PartesDaDuracao {
	const seguro = Math.max(0, Math.floor(totalSeconds));
	return { horas: Math.floor(seguro / 3600), minutos: Math.floor((seguro % 3600) / 60) };
}

const FORMATO_DATA_HORA = new Intl.DateTimeFormat('en-GB', {
	timeZone: SAO_PAULO,
	day: '2-digit',
	month: '2-digit',
	year: 'numeric',
	hour: '2-digit',
	minute: '2-digit',
	hourCycle: 'h23'
});

export function formatarDataHoraSaoPaulo(value: string, conector = ' '): string {
	const data = new Date(value);
	if (Number.isNaN(data.getTime())) return '';

	const partes = FORMATO_DATA_HORA.formatToParts(data);
	const valor = (tipo: Intl.DateTimeFormatPartTypes) =>
		partes.find((parte) => parte.type === tipo)?.value ?? '';

	return `${valor('day')}/${valor('month')}/${valor('year')}${conector}${valor('hour')}:${valor('minute')}`;
}
