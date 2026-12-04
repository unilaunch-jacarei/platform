import { describe, expect, test } from 'bun:test';
import {
	buildCompanionBackendPath,
	extractBearerToken,
	forwardCompanionHeaders,
	isCompanionBodySizeAllowed,
	isCompanionBodyWithinLimit,
	isCompanionMethodAllowed,
	MAX_COMPANION_BODY_BYTES
} from './companion-proxy';

const SESSION_ID = '11111111-1111-1111-1111-111111111111';

describe('companion proxy', () => {
	test.each([
		['me', '/api/v1/companion/me'],
		['projects', '/api/v1/companion/projects'],
		['tasks', '/api/v1/companion/tasks'],
		['sessions', '/api/v1/companion/sessions'],
		['sessions/active', '/api/v1/companion/sessions/active'],
		[`sessions/${SESSION_ID}`, `/api/v1/companion/sessions/${SESSION_ID}`],
		[`sessions/${SESSION_ID}/heartbeat`, `/api/v1/companion/sessions/${SESSION_ID}/heartbeat`],
		[`sessions/${SESSION_ID}/stop`, `/api/v1/companion/sessions/${SESSION_ID}/stop`],
		[`sessions/${SESSION_ID}/screenshots`, `/api/v1/companion/sessions/${SESSION_ID}/screenshots`]
	])('maps %s to the internal companion resource', (path, expected) => {
		expect(buildCompanionBackendPath(path)).toBe(expected);
	});

	test.each([
		undefined,
		'',
		'auth/login',
		'usuarios/me',
		'../usuarios',
		'sessions/../../usuarios',
		`sessions/${SESSION_ID}/screenshots/extra`,
		`sessions/${SESSION_ID}/delete`,
		'SESSIONS',
		`${'a'.repeat(201)}`
	])('rejects unsafe path %s', (path) => {
		expect(buildCompanionBackendPath(path)).toBeNull();
	});

	test('extracts only a well-formed bearer token', () => {
		expect(extractBearerToken(`Bearer ${'a'.repeat(32)}`)).toBe('a'.repeat(32));
		expect(extractBearerToken(`bearer ${'a'.repeat(32)}`)).toBe('a'.repeat(32));
		expect(extractBearerToken(null)).toBeNull();
		expect(extractBearerToken('Basic abc')).toBeNull();
		expect(extractBearerToken('Bearer short')).toBeNull();
		expect(extractBearerToken(`Bearer ${'a'.repeat(32)} extra`)).toBeNull();
	});

	test('forwards only the allowlisted headers and injects auth', () => {
		const headers = new Headers({
			authorization: 'Bearer incoming',
			cookie: 'session_token=secret',
			'content-type': 'application/json',
			accept: 'application/json',
			'x-request-id': 'request-1',
			'x-evil': 'nope'
		});
		const forwarded = forwardCompanionHeaders(headers, 'internal-token');

		expect(forwarded.get('authorization')).toBe('Bearer internal-token');
		expect(forwarded.get('content-type')).toBe('application/json');
		expect(forwarded.get('accept')).toBe('application/json');
		expect(forwarded.get('x-request-id')).toBe('request-1');
		expect(forwarded.get('cookie')).toBeNull();
		expect(forwarded.get('x-evil')).toBeNull();
	});

	test('enforces methods and body limits', () => {
		expect(isCompanionMethodAllowed('GET')).toBe(true);
		expect(isCompanionMethodAllowed('POST')).toBe(true);
		expect(isCompanionMethodAllowed('DELETE')).toBe(false);
		expect(isCompanionBodyWithinLimit(null)).toBe(true);
		expect(isCompanionBodyWithinLimit(String(MAX_COMPANION_BODY_BYTES))).toBe(true);
		expect(isCompanionBodyWithinLimit(String(MAX_COMPANION_BODY_BYTES + 1))).toBe(false);
		expect(isCompanionBodyWithinLimit('invalid')).toBe(false);
		expect(isCompanionBodySizeAllowed(MAX_COMPANION_BODY_BYTES)).toBe(true);
		expect(isCompanionBodySizeAllowed(MAX_COMPANION_BODY_BYTES + 1)).toBe(false);
	});
});
