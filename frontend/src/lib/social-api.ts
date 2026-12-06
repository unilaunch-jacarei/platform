import {
	parseComment,
	parseCommentPage,
	parsePost,
	type CommentItem,
	type CommentPage,
	type FeedPost
} from '#lib/social.ts';

type Parser<T> = (value: unknown) => T | null;

async function requestJson(path: string, init: RequestInit = {}): Promise<Response> {
	const headers = new Headers(init.headers);
	if (!headers.has('accept')) headers.set('accept', 'application/json');
	return fetch(path, { ...init, headers });
}

async function call<T>(path: string, init: RequestInit, parse: Parser<T>): Promise<T | null> {
	try {
		const response = await requestJson(path, init);
		if (!response.ok) return null;
		return parse(await response.json());
	} catch {
		return null;
	}
}

export function setPostLiked(postId: string, liked: boolean): Promise<FeedPost | null> {
	return call(`/api/posts/${postId}/like`, { method: liked ? 'DELETE' : 'POST' }, parsePost);
}

export function setPostSaved(postId: string, saved: boolean): Promise<FeedPost | null> {
	return call(`/api/posts/${postId}/bookmark`, { method: saved ? 'DELETE' : 'POST' }, parsePost);
}

export function fetchComments(postId: string, cursor?: string): Promise<CommentPage | null> {
	const params = new URLSearchParams({ limit: '20' });
	if (cursor) params.set('cursor', cursor);

	return call(`/api/posts/${postId}/comments?${params.toString()}`, {}, parseCommentPage);
}

export function createComment(
	postId: string,
	content: string
): Promise<CommentItem | null> {
	return call(
		`/api/posts/${postId}/comments`,
		{
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ content })
		},
		parseComment
	);
}

export function createReply(
	postId: string,
	commentId: string,
	content: string
): Promise<CommentItem | null> {
	return call(
		`/api/posts/${postId}/comments/${commentId}/reply`,
		{
			method: 'POST',
			headers: { 'content-type': 'application/json' },
			body: JSON.stringify({ content })
		},
		parseComment
	);
}

export function setCommentLiked(
	commentId: string,
	liked: boolean
): Promise<CommentItem | null> {
	return call(`/api/comments/${commentId}/like`, { method: liked ? 'DELETE' : 'POST' }, parseComment);
}
