export type HourTotal = {
	board_id: string;
	board_title: string;
	total_duration_seconds: number;
	sessions_count: number;
	last_session_at: string | null;
};

export type BoardMemberHours = {
	user: { id: string; email: string; nome: string | null };
	total_duration_seconds: number;
	sessions_count: number;
};

export type BoardHours = {
	board_id: string;
	board_title: string;
	total_duration_seconds: number;
	members: BoardMemberHours[];
};

type BackendRecord = Record<string, unknown>;

function asRecord(value: unknown): BackendRecord | null {
	return value && typeof value === 'object' ? (value as BackendRecord) : null;
}

function isNonNegativeNumber(value: unknown): value is number {
	return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

export function parseHourTotals(payload: unknown): HourTotal[] {
	if (!Array.isArray(payload)) return [];

	return payload.flatMap((item) => {
		const total = asRecord(item);
		if (
			!total ||
			typeof total.board_id !== 'string' ||
			typeof total.board_title !== 'string' ||
			!isNonNegativeNumber(total.total_duration_seconds) ||
			!isNonNegativeNumber(total.sessions_count)
		) {
			return [];
		}
		return [
			{
				board_id: total.board_id,
				board_title: total.board_title,
				total_duration_seconds: total.total_duration_seconds,
				sessions_count: total.sessions_count,
				last_session_at: typeof total.last_session_at === 'string' ? total.last_session_at : null
			}
		];
	});
}

export function parseBoardHours(payload: unknown): BoardHours | null {
	const board = asRecord(payload);
	if (
		!board ||
		typeof board.board_id !== 'string' ||
		typeof board.board_title !== 'string' ||
		!isNonNegativeNumber(board.total_duration_seconds) ||
		!Array.isArray(board.members)
	) {
		return null;
	}

	const members = board.members.flatMap((item) => {
		const member = asRecord(item);
		const user = asRecord(member?.user);
		if (
			!member ||
			!user ||
			typeof user.id !== 'string' ||
			typeof user.email !== 'string' ||
			!isNonNegativeNumber(member.total_duration_seconds) ||
			!isNonNegativeNumber(member.sessions_count)
		) {
			return [];
		}
		return [
			{
				user: {
					id: user.id,
					email: user.email,
					nome: typeof user.nome === 'string' ? user.nome : null
				},
				total_duration_seconds: member.total_duration_seconds,
				sessions_count: member.sessions_count
			}
		];
	});

	return {
		board_id: board.board_id,
		board_title: board.board_title,
		total_duration_seconds: board.total_duration_seconds,
		members
	};
}

export function formatHours(totalSeconds: number): string {
	const safe = Math.max(0, Math.floor(totalSeconds));
	const hours = Math.floor(safe / 3600);
	const minutes = Math.floor((safe % 3600) / 60);
	return hours > 0 ? `${hours}h ${String(minutes).padStart(2, '0')}min` : `${minutes}min`;
}
