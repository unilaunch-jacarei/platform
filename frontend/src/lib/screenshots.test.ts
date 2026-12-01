import { describe, expect, test } from 'bun:test';
import {
	formatCapturedAt,
	formatDuration,
	parseBoardScreenshots,
	screenshotContentUrl
} from './screenshots';

const user = { id: 'user-1', email: 'dev@example.com', nome: 'Dev' };
const screenshot = {
	id: 'shot-1',
	work_session_id: 'session-1',
	task_id: 'task-1',
	task_title: 'Implementar login',
	captured_at: '2026-11-30T18:00:00Z',
	content_type: 'image/png',
	width: 1280,
	height: 720,
	size_bytes: 1234,
	monitor_label: 'Monitor 1',
	user
};

describe('screenshot page parser', () => {
	test('parses groups and screenshots', () => {
		const parsed = parseBoardScreenshots({
			board_id: 'board-1',
			board_title: 'Produto X',
			total_screenshots: 1,
			tasks: [
				{
					task_id: 'task-1',
					task_title: 'Implementar login',
					column_name: 'Em andamento',
					assignee: user,
					total_duration_seconds: 3600,
					screenshots: [screenshot]
				}
			]
		});

		expect(parsed?.boardTitle).toBe('Produto X');
		expect(parsed?.tasks[0].assignee?.email).toBe('dev@example.com');
		expect(parsed?.tasks[0].screenshots[0].sessionId).toBe('session-1');
		expect(parsed?.tasks[0].screenshots[0].capturedAt).toBe('2026-11-30T18:00:00Z');
	});

	test('drops invalid screenshots but keeps valid groups', () => {
		const parsed = parseBoardScreenshots({
			board_id: 'board-1',
			board_title: 'Produto X',
			tasks: [
				{
					task_title: 'Tarefa',
					screenshots: [screenshot, { id: 'broken' }, null]
				}
			]
		});
		expect(parsed?.totalScreenshots).toBe(1);
		expect(parsed?.tasks[0].screenshots).toHaveLength(1);
	});

	test.each([null, {}, { board_id: 'x' }])('rejects invalid payload %s', (payload) => {
		expect(parseBoardScreenshots(payload)).toBeNull();
	});

	test('rejects a non-object payload', () => {
		expect(parseBoardScreenshots([])).toBeNull();
	});

	test('formats durations', () => {
		expect(formatDuration(0)).toBe('0s');
		expect(formatDuration(45)).toBe('45s');
		expect(formatDuration(600)).toBe('10min');
		expect(formatDuration(3660)).toBe('1h 01min');
		expect(formatDuration(Number.NaN)).toBe('0s');
	});

	test('builds safe content urls', () => {
		expect(screenshotContentUrl('abc')).toBe('/api/screenshots/abc');
		expect(screenshotContentUrl('a/b')).toBe('/api/screenshots/a%2Fb');
	});

	test('handles invalid dates', () => {
		expect(formatCapturedAt('not-a-date')).toBe('Data inválida');
	});
});
