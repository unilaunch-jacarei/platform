<script lang="ts">
	import {
		formatChartHours,
		formatWeekdayLong,
		formatWeekdayShort,
		type WeeklyActivityPoint
	} from '#lib/dashboard.ts';
	import { formatHours } from '#lib/hours.ts';

	let { points }: { points: WeeklyActivityPoint[] } = $props();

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
		{#each points as point (point.date)}
			<li class="day">
				<span class="value" aria-hidden="true">{formatChartHours(point.duration_seconds)}</span>
				<span class="track" aria-hidden="true">
					<span
						class="fill"
						class:empty={point.duration_seconds === 0}
						class:peak={point.duration_seconds === max && max > 0}
						style:height={height(point)}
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
		color: var(--muted-foreground);
		font: 600 0.68rem var(--app-font-body);
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}

	.track {
		position: relative;
		display: flex;
		width: 100%;
		height: 9rem;
		max-width: 2.75rem;
		align-items: flex-end;
		border-bottom: 1px solid var(--border);
	}

	.fill {
		width: 100%;
		min-height: 0.25rem;
		border-radius: 0.25rem 0.25rem 0 0;
		background: color-mix(in srgb, var(--primary) 40%, var(--card));
		transition: height 300ms ease;
	}

	.fill.peak {
		background: var(--primary);
	}

	.fill.empty {
		background: transparent;
	}

	.label {
		color: var(--muted-foreground);
		font: 600 0.68rem var(--app-font-body);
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
