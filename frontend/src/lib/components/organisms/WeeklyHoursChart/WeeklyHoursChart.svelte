<script lang="ts">
	import {
		formatChartHours,
		formatWeekdayLong,
		formatWeekdayShort,
		type WeeklyActivityPoint
	} from '#lib/dashboard.ts';
	import { formatHours } from '#lib/hours.ts';

	let { points }: { points: WeeklyActivityPoint[] } = $props();

	const COLORS = [
		'var(--chart-1)',
		'var(--chart-2)',
		'var(--chart-3)',
		'var(--chart-4)',
		'var(--chart-5)',
		'var(--chart-2)',
		'var(--chart-1)'
	];

	let max = $derived(points.reduce((highest, point) => Math.max(highest, point.duration_seconds), 0));
	let total = $derived(points.reduce((sum, point) => sum + point.duration_seconds, 0));

	function height(point: WeeklyActivityPoint): string {
		if (max === 0) return '0%';
		return `${(point.duration_seconds / max) * 100}%`;
	}
</script>

<figure class="weekly-chart">
	<figcaption class="sr-only">
		Horas trabalhadas por dia na semana corrente, de segunda a domingo. Total de
		{formatHours(total)}.
	</figcaption>
	<ol class="bars">
		{#each points as point, index (point.date)}
			<li class="day">
				<span class="value" aria-hidden="true">{formatChartHours(point.duration_seconds)}</span>
				<span class="track" aria-hidden="true">
					<span
						class="fill"
						class:empty={point.duration_seconds === 0}
						style:height={height(point)}
						style:--bar-color={COLORS[index % COLORS.length]}
					></span>
				</span>
				<span class="label" aria-hidden="true">{formatWeekdayShort(point.date)}</span>
				<span class="sr-only">
					{formatWeekdayLong(point.date)}: {formatHours(point.duration_seconds)}
				</span>
			</li>
		{/each}
	</ol>
</figure>

<style>
	.weekly-chart {
		margin: 0;
		padding: 0;
	}

	.bars {
		display: grid;
		grid-template-columns: repeat(7, minmax(0, 1fr));
		gap: clamp(0.4rem, 1.4vw, 1rem);
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.day {
		display: grid;
		grid-template-rows: auto auto auto;
		gap: 0.5rem;
		justify-items: center;
	}

	.value {
		color: #a9b4d1;
		font: 700 0.68rem var(--app-font-display);
		white-space: nowrap;
	}

	.track {
		position: relative;
		display: flex;
		width: 100%;
		height: 9rem;
		max-width: 3rem;
		align-items: flex-end;
		border-bottom: 1px dashed #353c68;
	}

	.fill {
		width: 100%;
		min-height: 0.3rem;
		border-radius: 0.45rem 0.45rem 0 0;
		background: linear-gradient(180deg, var(--bar-color), color-mix(in srgb, var(--bar-color) 55%, #0a0d1f));
		box-shadow: 0 0 18px color-mix(in srgb, var(--bar-color) 35%, transparent);
	}

	.fill.empty {
		background: #262c4c;
		box-shadow: none;
	}

	.label {
		color: #808cab;
		font: 700 0.66rem var(--app-font-display);
		text-transform: uppercase;
	}

	@media (max-width: 620px) {
		.day {
			grid-template-rows: auto 6rem auto;
		}

		.value {
			font-size: 0.6rem;
		}
	}
</style>
