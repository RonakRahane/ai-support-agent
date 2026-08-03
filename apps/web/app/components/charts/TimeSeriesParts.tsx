'use client';

import { smoothPath } from './scale';
import type { Series } from './TimeSeries';

export const MARGIN = { top: 10, right: 8, bottom: 24, left: 34 };
const GAP = 1.5;
const RADIUS = 3;
const SURFACE = 'var(--color-surface)';
const GRID = 'var(--color-ghost)';
const INK = 'var(--color-foreground)';

export type Plot = { w: number; h: number; ticks: number[]; top: number; y: (v: number) => number; slot: number; x: (i: number) => number; columns: boolean };

export function Columns<P extends { date: string }>({ points, series, total, plot, hover }: {
    points: P[]; series: Series<P>[]; total: (p: P) => number; plot: Plot; hover: number | null;
}) {
    const bar = Math.max(3, Math.min(40, plot.slot * 0.6));
    return (
        <g>
            {points.map((p, i) => {
                const sum = total(p);
                const x = plot.x(i) + (plot.slot - bar) / 2;
                if (sum <= 0) {
                    return <rect key={p.date} x={x} y={plot.y(0) - 2} width={bar} height={2} fill={GRID} />;
                }
                const topY = plot.y(sum);
                let running = 0;
                const clipId = `clip-${p.date}-${i}`;
                return (
                    <g key={p.date}>
                        <defs>
                            <clipPath id={clipId}>
                                <rect x={x} y={topY} width={bar} height={plot.y(0) - topY + RADIUS} rx={RADIUS} ry={RADIUS} />
                            </clipPath>
                        </defs>
                        <g clipPath={`url(#${clipId})`}>
                            {series.map((s) => {
                                const v = s.value(p);
                                if (v <= 0) return null;
                                const y0 = plot.y(running + v);
                                const y1 = plot.y(running);
                                running += v;
                                return (
                                    <rect key={s.key} x={x} y={y0} width={bar} height={Math.max(0, y1 - y0)}
                                        fill={s.color} stroke={SURFACE} strokeWidth={GAP} />
                                );
                            })}
                        </g>
                        {hover === i && (
                            <rect x={x - 1} y={topY - 1} width={bar + 2} height={plot.y(0) - topY + 2} rx={RADIUS + 1}
                                fill="none" stroke={INK} strokeWidth={1} />
                        )}
                    </g>
                );
            })}
        </g>
    );
}

export function Areas<P extends { date: string }>({ points, series, plot, hover }: {
    points: P[]; series: Series<P>[]; plot: Plot; hover: number | null;
}) {
    const centre = (i: number) => plot.x(i) + plot.slot / 2;
    const stacks: { x: number; lower: number; upper: number }[][] = [];
    const running = points.map(() => 0);
    for (const s of series) {
        stacks.push(points.map((p, i) => {
            const lower = running[i]!;
            running[i] = lower + s.value(p);
            return { x: centre(i), lower, upper: running[i]! };
        }));
    }
    const top = stacks[stacks.length - 1] ?? [];
    return (
        <g>
            {stacks.map((band, k) => {
                const s = series[k]!;
                const upper = band.map((b) => ({ x: b.x, y: plot.y(b.upper) }));
                const lower = [...band].reverse().map((b) => ({ x: b.x, y: plot.y(b.lower) }));
                const area = `${smoothPath(upper)}L${lower[0]!.x},${lower[0]!.y}${smoothPath(lower).replace(/^M[^CL]*/, '')}Z`;
                // No outline on bands: a stroke draws a flat stripe along the baseline where a series is empty.
                return <path key={s.key} d={area} fill={s.color} fillOpacity={0.32} stroke="none" />;
            })}
            {top.length > 0 && (
                <path d={smoothPath(top.map((b) => ({ x: b.x, y: plot.y(b.upper) })))} fill="none"
                    stroke="color-mix(in oklab, var(--color-foreground) 70%, transparent)" strokeWidth={1.5} strokeLinejoin="round" strokeLinecap="round" />
            )}
            {hover !== null && (
                <g>
                    <line x1={centre(hover)} x2={centre(hover)} y1={MARGIN.top} y2={plot.y(0)}
                        stroke="color-mix(in oklab, var(--color-foreground) 35%, transparent)" strokeWidth={1} strokeDasharray="2 3" />
                    {stacks.map((band, k) => (
                        <circle key={series[k]!.key} cx={centre(hover)} cy={plot.y(band[hover]!.upper)} r={4}
                            fill={series[k]!.color} stroke={SURFACE} strokeWidth={2} />
                    ))}
                </g>
            )}
        </g>
    );
}

export function HoverCard({ left, width, title, headline, rows }: {
    left: number; width: number; title: string; headline: string;
    rows: { color?: string; label: string; value: string }[];
}) {
    const flip = left > width * 0.66;
    return (
        <div
            className="pointer-events-none absolute top-0 z-10 min-w-[168px] rounded-lg border border-ghost bg-card px-3 py-2.5 shadow-lg text-[11px]"
            style={{ left: flip ? undefined : left + 12, right: flip ? width - left + 12 : undefined }}
            role="presentation"
        >
            <p className="text-muted">{title}</p>
            <p className="text-[14px] font-medium text-foreground tabular-nums mt-0.5 mb-1.5">{headline}</p>
            <ul className="space-y-1">
                {rows.map((r) => (
                    <li key={r.label} className="flex items-center justify-between gap-4">
                        <span className="flex items-center gap-1.5 text-muted">
                            {r.color ? <span className="inline-block h-2 w-2 rounded-full" style={{ background: r.color }} aria-hidden /> : <span className="inline-block h-2 w-2" aria-hidden />}
                            {r.label}
                        </span>
                        <span className="text-foreground tabular-nums">{r.value}</span>
                    </li>
                ))}
            </ul>
        </div>
    );
}
