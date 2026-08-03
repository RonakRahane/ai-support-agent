'use client';

import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { indexAt, labelIndexes, longDate, niceTicks, shortDate } from './scale';
import { Areas, Columns, HoverCard, MARGIN } from './TimeSeriesParts';

export interface Series<P> {
    key: string;
    label: string;
    color: string;
    value: (point: P) => number;
}

export interface TimeSeriesProps<P extends { date: string }> {
    points: P[];
    series: Series<P>[];
    total: (point: P) => number;
    unit: string;
    extra?: (point: P) => { label: string; value: string }[];
    height?: number;
    columnsUpTo?: number;
    title: string;
}

const GRID = 'var(--color-ghost)';
const INK_MUTED = 'var(--color-muted)';

export function useWidth<T extends HTMLElement>(fallback: number) {
    const ref = useRef<T>(null);
    const [width, setWidth] = useState(fallback);
    useEffect(() => {
        const el = ref.current;
        if (!el) return;
        const apply = () => setWidth(Math.max(120, Math.round(el.getBoundingClientRect().width)));
        apply();
        const observer = new ResizeObserver(apply);
        observer.observe(el);
        return () => observer.disconnect();
    }, []);
    return { ref, width };
}

export function TimeSeries<P extends { date: string }>({
    points, series, total, unit, extra, height = 200, columnsUpTo = 31, title,
}: TimeSeriesProps<P>) {
    const { ref, width } = useWidth<HTMLDivElement>(720);
    const [hover, setHover] = useState<number | null>(null);
    const tableId = useId();

    const plot = useMemo(() => {
        const w = Math.max(1, width - MARGIN.left - MARGIN.right);
        const h = height - MARGIN.top - MARGIN.bottom;
        const max = Math.max(1, ...points.map(total));
        const ticks = niceTicks(max, 3);
        const top = ticks[ticks.length - 1] ?? 1;
        const y = (v: number) => MARGIN.top + h - (v / top) * h;
        const slot = w / Math.max(1, points.length);
        const x = (i: number) => MARGIN.left + slot * i;
        return { w, h, ticks, top, y, slot, x, columns: points.length <= columnsUpTo };
    }, [width, height, points, total, columnsUpTo]);

    if (points.length === 0) {
        return <p className="text-[13px] text-muted py-8 text-center">No days in this range.</p>;
    }

    const labels = labelIndexes(points.length, Math.max(3, Math.floor(plot.w / 72)));
    const hovered = hover === null ? null : points[hover] ?? null;
    const rangeTotal = points.reduce((sum, p) => sum + total(p), 0);
    const busiest = points.reduce((best, p) => (total(p) > total(best) ? p : best), points[0]!);

    return (
        <div>
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1.5 mb-3 text-[11px]">
                <ul className="flex flex-wrap items-center gap-x-3.5 gap-y-1">
                    {series.map((s) => (
                        <li key={s.key} className="flex items-center gap-1.5 text-muted">
                            <span className="inline-block h-2 w-2 rounded-full" style={{ background: s.color }} aria-hidden />
                            {s.label}
                        </li>
                    ))}
                </ul>
                <p className="text-muted tabular-nums">
                    <span className="text-foreground font-medium">{rangeTotal.toLocaleString()}</span> {unit} in range
                    {' · '}busiest {shortDate(busiest.date)} ({total(busiest).toLocaleString()})
                </p>
            </div>

            <div ref={ref} className="relative select-none">
                <svg
                    width={width}
                    height={height}
                    role="img"
                    aria-label={`${title}: ${rangeTotal} ${unit} across ${points.length} days`}
                    aria-describedby={tableId}
                    className="block overflow-visible"
                    onMouseMove={(e) => {
                        const rect = e.currentTarget.getBoundingClientRect();
                        setHover(indexAt(e.clientX - rect.left, MARGIN.left, plot.w, points.length));
                    }}
                    onMouseLeave={() => setHover(null)}
                >
                    {plot.ticks.map((t) => (
                        <g key={t}>
                            <line x1={MARGIN.left} x2={width - MARGIN.right} y1={plot.y(t)} y2={plot.y(t)}
                                stroke={GRID} strokeWidth={1} shapeRendering="crispEdges" />
                            <text x={MARGIN.left - 8} y={plot.y(t)} dy="0.32em" textAnchor="end"
                                fontSize={10} fill={INK_MUTED} className="tabular-nums">{t.toLocaleString()}</text>
                        </g>
                    ))}

                    {hover !== null && (
                        <rect x={plot.x(hover)} y={MARGIN.top - 4} width={plot.slot} height={plot.h + 8}
                            rx={4} fill="color-mix(in oklab, var(--color-foreground) 6%, transparent)" />
                    )}

                    {plot.columns
                        ? <Columns points={points} series={series} total={total} plot={plot} hover={hover} />
                        : <Areas points={points} series={series} plot={plot} hover={hover} />}

                    <line x1={MARGIN.left} x2={width - MARGIN.right} y1={plot.y(0)} y2={plot.y(0)}
                        stroke="color-mix(in oklab, var(--color-foreground) 28%, transparent)" strokeWidth={1} shapeRendering="crispEdges" />
                    {labels.map((i) => (
                        <text key={points[i]!.date} x={plot.x(i) + plot.slot / 2} y={height - 6}
                            textAnchor={i === points.length - 1 && plot.slot < 40 ? 'end' : i === 0 && plot.slot < 40 ? 'start' : 'middle'}
                            fontSize={10} fill={INK_MUTED} className="tabular-nums">
                            {shortDate(points[i]!.date)}
                        </text>
                    ))}
                </svg>

                {hovered && hover !== null && (
                    <HoverCard
                        left={plot.x(hover) + plot.slot / 2}
                        width={width}
                        title={longDate(hovered.date)}
                        headline={`${total(hovered).toLocaleString()} ${unit}`}
                        rows={[
                            ...series.map((s) => ({ color: s.color, label: s.label, value: s.value(hovered).toLocaleString() })),
                            ...(extra ? extra(hovered).map((r) => ({ label: r.label, value: r.value })) : []),
                        ]}
                    />
                )}
            </div>

            {/* sr-only on a wrapper, not the table: a table grows to fit its rows and widened the page on phones. */}
            <div className="sr-only">
                <table id={tableId}>
                    <caption>{title}</caption>
                    <thead><tr><th>Day</th>{series.map((s) => <th key={s.key}>{s.label}</th>)}<th>Total</th></tr></thead>
                    <tbody>
                        {points.map((p) => (
                            <tr key={p.date}><td>{p.date}</td>{series.map((s) => <td key={s.key}>{s.value(p)}</td>)}<td>{total(p)}</td></tr>
                        ))}
                    </tbody>
                </table>
            </div>
        </div>
    );
}
