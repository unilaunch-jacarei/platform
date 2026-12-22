type CommentDraft = {
	content: string;
	error: string | null;
	submitting: boolean;
};

export function createCommentDraft(): CommentDraft {
	return { content: '', error: null, submitting: false };
}

export type CommentDrafts = {
	root: CommentDraft;
	replies: Record<string, CommentDraft>;
};

export function createCommentDrafts(): CommentDrafts {
	const drafts = $state<CommentDrafts>({ root: createCommentDraft(), replies: {} });
	return drafts;
}
