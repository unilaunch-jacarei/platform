export type User = {
	id: string;
	email: string;
	nome: string | null;
};

export type Project = {
	id: string;
	title: string;
	description: string | null;
	role: string;
	inProgressTaskCount: number;
};

export type Task = {
	id: string;
	boardId: string;
	boardTitle: string;
	columnId: string;
	columnName: string;
	title: string;
	description: string | null;
	priority: string;
	dueDate: string | null;
	updatedAt: string;
};

export type WorkSession = {
	id: string;
	taskId: string | null;
	boardId: string;
	boardTitle: string | null;
	taskTitle: string | null;
	startedAt: string;
	lastHeartbeatAt: string;
	endedAt: string | null;
	durationSeconds: number;
	status: 'active' | 'finished';
};

export type ActiveSessionView = {
	session: WorkSession;
	lastCaptureAt: string | null;
	lastCaptureError: string | null;
	uploadedCount: number;
	captureUnavailable: boolean;
};

export type AppConfig = {
	platformUrl: string;
	capturePermissionGranted: boolean;
};

export type BootstrapResponse = {
	config: AppConfig;
	user: User | null;
	activeSession: ActiveSessionView | null;
	sessionPersisted: boolean;
	connectionError: string | null;
};

export type LoginResult = {
	user: User;
	sessionPersisted: boolean;
	config: AppConfig;
};

export type WorkspaceResponse = {
	projects: Project[];
	tasks: Task[];
	activeSession: ActiveSessionView | null;
};

export type ToastMessage = {
	level: 'info' | 'success' | 'warning' | 'error';
	message: string;
};

export type NormalizedError = {
	message: string;
	code: string;
	status: number | null;
};
