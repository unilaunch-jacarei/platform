<script lang="ts">
	const paths = {
		grid: 'M3 3h7v7H3z M14 3h7v7h-7z M14 14h7v7h-7z M3 14h7v7H3z',
		folder: 'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M8 11v5 M12 11v3 M16 11v4',
		settings: 'M4 7h3m4 0h9M4 17h9m4 0h3 M11 7a2 2 0 1 1-4 0 2 2 0 0 1 4 0z M17 17a2 2 0 1 1-4 0 2 2 0 0 1 4 0z',
		logout: 'M10 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h5 M9 12h12 M17 8l4 4-4 4',
		refresh: 'M20 7a9 9 0 1 0 1 9 M20 3v4h-4',
		clipboard: 'M9 5H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-3 M10 3h4a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z M9 12h6 M9 16h6',
		capture: 'M4 4h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M8 22h8 M12 18v4 M9 8H6v3 M15 14h3v-3',
		arrow: 'M5 12h14 m-7-7 7 7-7 7',
		flag: 'M4 22V3 M4 4c6-5 10 5 16 0v12c-6 5-10-5-16 0',
		calendar: 'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z M16 3v4 M8 3v4 M3 10h18',
		stop: 'M8 5h8a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z',
		check: 'm20 6-11 11-5-5',
		info: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0z M12 11v5 M12 8h.01',
		close: 'm6 6 12 12 M18 6 6 18',
		alert: 'M12 8v4 M12 16h.01 M10.3 4.8l-7 12.4A2 2 0 0 0 5 20h14a2 2 0 0 0 1.7-2.8l-7-12.4a2 2 0 0 0-3.4 0z'
	};
	let { name, size = 16 }: { name: keyof typeof paths; size?: number } = $props();
</script>

<svg
	aria-hidden="true"
	width={size}
	height={size}
	viewBox="0 0 24 24"
	fill="none"
	stroke="currentColor"
	stroke-width="2"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	<path d={paths[name]} />
</svg>

<style>
	svg {
		flex-shrink: 0;
	}
</style>
