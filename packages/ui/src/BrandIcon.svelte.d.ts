import type { Component } from 'svelte';

declare const BrandIcon: Component<{
	size?: 'sm' | 'md' | 'lg';
	class?: string;
}>;

export default BrandIcon;
