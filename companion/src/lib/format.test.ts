import { describe, expect, test } from 'bun:test';
import {
	formatClock,
	formatDateTime,
	formatDuration,
	formatElapsed,
	greeting,
	initials,
	priorityLabel,
	roleLabel
} from './format';

describe('companion formatting', () => {
	test('formats clocks and elapsed time', () => {
		expect(formatClock(0)).toBe('00:00:00');
		expect(formatClock(61_000)).toBe('00:01:01');
		expect(formatClock(3_661_000)).toBe('01:01:01');
		expect(formatElapsed('2026-11-30T18:00:00Z', Date.parse('2026-11-30T18:05:09Z'))).toBe(
			'00:05:09'
		);
		expect(formatElapsed('invalid')).toBe('00:00:00');
	});

	test('formats durations', () => {
		expect(formatDuration(0)).toBe('0min');
		expect(formatDuration(60)).toBe('1min');
		expect(formatDuration(3_660)).toBe('1h 01min');
	});

	test('formats dates and initials', () => {
		expect(formatDateTime(null)).toBe('—');
		expect(formatDateTime('invalid')).toBe('—');
		expect(initials('Ada Lovelace', 'ada@example.com')).toBe('AL');
		expect(initials(null, 'grace.hopper@example.com')).toBe('GH');
		expect(initials(null, 'single@example.com')).toBe('S');
	});

	test('translates labels', () => {
		expect(priorityLabel('urgent')).toBe('Urgente');
		expect(priorityLabel('custom')).toBe('custom');
		expect(roleLabel('viewer')).toBe('Cliente');
		expect(roleLabel('other')).toBe('other');
	});

	test('greets according to the time of day', () => {
		expect(greeting(new Date('2026-11-30T09:00:00'))).toBe('Bom dia');
		expect(greeting(new Date('2026-11-30T15:00:00'))).toBe('Boa tarde');
		expect(greeting(new Date('2026-11-30T21:00:00'))).toBe('Boa noite');
	});
});
