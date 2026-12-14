import { invoke } from '@tauri-apps/api/core';
import type {
	ActiveSessionView,
	AppConfig,
	BootstrapResponse,
	LoginResult,
	NormalizedError,
	WorkspaceResponse,
	WorkSession
} from './types';

export function normalizeError(error: unknown): NormalizedError {
	if (typeof error === 'string') {
		return { message: error, code: 'unknown', status: null };
	}
	if (error && typeof error === 'object') {
		const record = error as Record<string, unknown>;
		return {
			message:
				typeof record.message === 'string'
					? record.message
					: 'Não foi possível concluir a operação.',
			code: typeof record.code === 'string' ? record.code : 'unknown',
			status: typeof record.status === 'number' ? record.status : null
		};
	}
	return { message: 'Não foi possível concluir a operação.', code: 'unknown', status: null };
}

export async function bootstrap(): Promise<BootstrapResponse> {
	return invoke<BootstrapResponse>('bootstrap');
}

export async function login(
	email: string,
	password: string,
	platformUrl: string
): Promise<LoginResult> {
	return invoke<LoginResult>('login', { email, password, platformUrl });
}

export async function logout(): Promise<void> {
	return invoke<void>('logout');
}

export async function verifyCapturePermission(): Promise<AppConfig> {
	return invoke<AppConfig>('verify_capture_permission');
}

export async function getWorkspace(): Promise<WorkspaceResponse> {
	return invoke<WorkspaceResponse>('get_workspace');
}

export async function startWork(taskId: string): Promise<ActiveSessionView> {
	return invoke<ActiveSessionView>('start_work', { taskId });
}

export async function stopWork(): Promise<WorkSession> {
	return invoke<WorkSession>('stop_work');
}

export type EarnedBadge = {
	award_id: string;
	badge: { name: string; tier: 'common' | 'rare' | 'legendary'; relief_svg: string | null };
};

export function evaluateBadges(): Promise<EarnedBadge[]> {
	return invoke('evaluate_badges');
}

export async function getActiveSession(): Promise<ActiveSessionView | null> {
	return invoke<ActiveSessionView | null>('get_active_session');
}

export async function getAppVersion(): Promise<string> {
	return invoke<string>('get_app_version');
}
