export type ScreenshotUser = {
	id: string;
	email: string;
	nome: string | null;
};

export type ScreenshotItem = {
	id: string;
	sessionId: string;
	taskId: string | null;
	taskTitle: string;
	capturedAt: string;
	contentType: string;
	width: number;
	height: number;
	sizeBytes: number;
	monitorLabel: string | null;
	user: ScreenshotUser;
};

export type ScreenshotTaskGroup = {
	taskId: string | null;
	taskTitle: string;
	columnName: string | null;
	assignee: ScreenshotUser | null;
	totalDurationSeconds: number;
	screenshots: ScreenshotItem[];
};

export type BoardScreenshots = {
	boardId: string;
	boardTitle: string;
	totalScreenshots: number;
	tasks: ScreenshotTaskGroup[];
};

type RecordValue = Record<string, unknown>;

function asRecord(value: unknown): RecordValue | null {
	return value && typeof value === 'object' ? (value as RecordValue) : null;
}

export function parseScreenshotUser(value: unknown): ScreenshotUser | null {
	const user = asRecord(value);
	if (!user || typeof user.id !== 'string' || typeof user.email !== 'string') return null;
	return {
		id: user.id,
		email: user.email,
		nome: typeof user.nome === 'string' ? user.nome : null
	};
}

function parseScreenshot(value: unknown, fallbackTaskTitle: string): ScreenshotItem | null {
	const item = asRecord(value);
	if (
		!item ||
		typeof item.id !== 'string' ||
		typeof item.work_session_id !== 'string' ||
		typeof item.captured_at !== 'string'
	) {
		return null;
	}

	const user = parseScreenshotUser(item.user);
	if (!user) return null;

	return {
		id: item.id,
		sessionId: item.work_session_id,
		taskId: typeof item.task_id === 'string' ? item.task_id : null,
		taskTitle: typeof item.task_title === 'string' ? item.task_title : fallbackTaskTitle,
		capturedAt: item.captured_at,
		contentType: typeof item.content_type === 'string' ? item.content_type : 'image/jpeg',
		width: typeof item.width === 'number' ? item.width : 0,
		height: typeof item.height === 'number' ? item.height : 0,
		sizeBytes: typeof item.size_bytes === 'number' ? item.size_bytes : 0,
		monitorLabel: typeof item.monitor_label === 'string' ? item.monitor_label : null,
		user
	};
}

function parseTaskGroup(value: unknown): ScreenshotTaskGroup | null {
	const task = asRecord(value);
	if (!task || typeof task.task_title !== 'string') return null;

	const screenshots = Array.isArray(task.screenshots)
		? task.screenshots.flatMap((item) => {
				const screenshot = parseScreenshot(item, task.task_title as string);
				return screenshot ? [screenshot] : [];
			})
		: [];

	return {
		taskId: typeof task.task_id === 'string' ? task.task_id : null,
		taskTitle: task.task_title,
		columnName: typeof task.column_name === 'string' ? task.column_name : null,
		assignee: parseScreenshotUser(task.assignee),
		totalDurationSeconds:
			typeof task.total_duration_seconds === 'number' ? task.total_duration_seconds : 0,
		screenshots
	};
}

export function parseBoardScreenshots(payload: unknown): BoardScreenshots | null {
	const board = asRecord(payload);
	if (
		!board ||
		typeof board.board_id !== 'string' ||
		typeof board.board_title !== 'string' ||
		!Array.isArray(board.tasks)
	) {
		return null;
	}

	const tasks = board.tasks.flatMap((item) => {
		const group = parseTaskGroup(item);
		return group ? [group] : [];
	});

	return {
		boardId: board.board_id,
		boardTitle: board.board_title,
		totalScreenshots:
			typeof board.total_screenshots === 'number'
				? board.total_screenshots
				: tasks.reduce((total, task) => total + task.screenshots.length, 0),
		tasks
	};
}

export function formatDuration(seconds: number): string {
	const safe = Number.isFinite(seconds) && seconds > 0 ? Math.floor(seconds) : 0;
	const hours = Math.floor(safe / 3600);
	const minutes = Math.floor((safe % 3600) / 60);
	if (hours > 0) return `${hours}h ${String(minutes).padStart(2, '0')}min`;
	if (minutes > 0) return `${minutes}min`;
	return `${safe}s`;
}

export function formatCapturedAt(value: string): string {
	const date = new Date(value);
	if (Number.isNaN(date.getTime())) return 'Data inválida';
	return date.toLocaleString('pt-BR', {
		day: '2-digit',
		month: '2-digit',
		hour: '2-digit',
		minute: '2-digit'
	});
}

export function screenshotContentUrl(id: string): string {
	return `/api/screenshots/${encodeURIComponent(id)}`;
}
