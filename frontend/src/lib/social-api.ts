import {
	parseComment,
	parseCommentPage,
	parsePost,
	type CommentItem,
	type CommentPage,
	type FeedPost
} from '#lib/social.ts';

async function requestJson(path: string, init: RequestInit = {}): Promise<Response> {
	const headers = new Headers(init.headers);
	if (!headers.has('accept')) headers.set('accept', 'application/json');
	return fetch(path, { ...init, headers });
}

async function parseResponse<T>(
	response: Response,
	parse: (value: unknown) => T | null
): Promise<T | null> {
	if (!response.ok) return null;
	try {
		return parse(await response.json());
	} catch {
		return null;
	}
}

export async function setPostLiked(postId: string, liked: boolean): Promise<FeedPost | null> {
	try {
		const response = await requestJson(`/api/posts/${postId}/like`, {
			method: liked ? 'DELETE' : 'POST'
		});
		return parseResponse(response, parsePost);
	} catch {
		return null;
	}
}

export async function setPostSaved(postId: string, saved: boolean): Promise<FeedPost | null> {
	try {
		const response = await requestJson(`/api/posts/${postId}/bookmark`, {
			method: saved ? 'DELETE' : 'POST'
		});
		return parseResponse(response, parsePost);
	} catch {
		return null;
	}
}

export async function fetchComments(postId: string, cursor?: string): Promise<CommentPage | null> {
	const params = new URLSearchParams({ limit: '20' });
	if (cursor) params.set('cursor', cursor);

	try {
		const response = await requestJson(`/api/posts/${postId}/comments?${params.toString()}`);
		return parseResponse(response, parseCommentPage);
	} catch {
		return null;
	}
}

export async function createComment(
	postId: string,
	content: string
): Promise<CommentItem | null> {
	try {
		const response = await requestJson(`/api/posts/${postId}/comments`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ content })
		});
		return parseResponse(response, parseComment);
	} catch {
		return null;
	}
}

export async function createReply(
	postId: string,
	commentId: string,
	content: string
): Promise<CommentItem | null> {
	try {
		const response = await requestJson(`/api/posts/${postId}/comments/${commentId}/reply`, {
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ content })
		});
		return parseResponse(response, parseComment);
	} catch {
		return null;
	}
}

export async function setCommentLiked(
	commentId: string,
	liked: boolean
): Promise<CommentItem | null> {
	try {
		const response = await requestJson(`/api/comments/${commentId}/like`, {
			method: liked ? 'DELETE' : 'POST'
		});
		return parseResponse(response, parseComment);
	} catch {
		return null;
	}
}
