const SECOND = 1000;
const MINUTE = 60 * SECOND;
const HOUR = 60 * MINUTE;

export function parseDate(value: string | null | undefined): number | null {
	if (!value) return null;
	const parsed = Date.parse(value);
	return Number.isNaN(parsed) ? null : parsed;
}

export function formatElapsed(startedAt: string, now = Date.now()): string {
	const started = parseDate(startedAt);
	if (started === null) return '00:00:00';
	const elapsed = Math.max(0, now - started);
	return formatClock(elapsed);
}

export function formatClock(milliseconds: number): string {
	const totalSeconds = Math.max(0, Math.floor(milliseconds / SECOND));
	const hours = Math.floor(totalSeconds / 3600);
	const minutes = Math.floor((totalSeconds % 3600) / 60);
	const seconds = totalSeconds % 60;
	return [hours, minutes, seconds].map((part) => String(part).padStart(2, '0')).join(':');
}

export function formatDuration(seconds: number): string {
	if (!Number.isFinite(seconds) || seconds <= 0) return '0min';
	const totalMinutes = Math.floor(seconds / 60);
	const hours = Math.floor(totalMinutes / 60);
	const minutes = totalMinutes % 60;
	if (hours > 0) return `${hours}h ${String(minutes).padStart(2, '0')}min`;
	return `${Math.max(1, totalMinutes)}min`;
}

export function formatDateTime(value: string | null): string {
	const timestamp = parseDate(value);
	if (timestamp === null) return '—';
	return new Date(timestamp).toLocaleString('pt-BR', {
		day: '2-digit',
		month: '2-digit',
		hour: '2-digit',
		minute: '2-digit'
	});
}

export function formatDueDate(value: string | null): string | null {
	const timestamp = parseDate(value);
	if (timestamp === null) return null;
	return new Date(timestamp).toLocaleDateString('pt-BR', {
		day: '2-digit',
		month: '2-digit'
	});
}

export function initials(name: string | null, email: string): string {
	const source = name?.trim() || email.split('@')[0];
	const parts = source.split(/[\s@._-]+/).filter(Boolean);
	return (parts[0]?.[0] ?? '?').concat(parts[1]?.[0] ?? '').toUpperCase().slice(0, 2);
}

export function priorityLabel(priority: string): string {
	const labels: Record<string, string> = {
		low: 'Baixa',
		medium: 'Média',
		high: 'Alta',
		urgent: 'Urgente'
	};
	return labels[priority] ?? priority;
}

export function roleLabel(role: string): string {
	const labels: Record<string, string> = {
		owner: 'Dono',
		admin: 'Administrador',
		member: 'Membro',
		viewer: 'Cliente'
	};
	return labels[role] ?? role;
}

export function greeting(date = new Date()): string {
	const hour = date.getHours();
	if (hour < 12) return 'Bom dia';
	if (hour < 18) return 'Boa tarde';
	return 'Boa noite';
}
