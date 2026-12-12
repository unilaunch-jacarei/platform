export type BackendRecord = Record<string, unknown>;

export function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' && !Array.isArray(value)
		? (value as BackendRecord)
		: null;
}

export function asCount(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? Math.floor(value) : 0;
}
