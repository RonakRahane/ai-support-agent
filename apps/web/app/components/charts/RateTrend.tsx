'use client';

// Periods with nothing to count are gaps, not zeros.

import { useId, useMemo, useState } from 'react';

import { indexAt, labelIndexes, shortDate, smoothPath, unbrokenRuns } from './scale';
import { useWidth } from './TimeSeries';
import { HoverCard, MARGIN } from './TimeSeriesParts';

export interface RatePoint {
    date: string;
    rate: number | null;
}

export interface RateCard {
    title: string;
    headline: string;
    rows: { label: string; value: string }[];
}

const TICKS = [0, 50, 100];
const GRID = 'var(--color-ghost)';
const INK = 'var(--color-foreground)';
const INK_MUTED = 'var(--color-muted)';
const CARD = 'var(--color-card)';

type Scale = { w: number; slot: number; x: (i: number) => number; y: (rate: number) => number };

export function RateTrend<P extends RatePoint>({ points, color, title, describe, format, height = 180 }: {
    points: P[];
    color: string;
    title: string;
    describe: (point: P) => RateCard;
    format: (rate: number) => string;
    height?: number;
}) {
    const { ref, width } = useWidth<HTMLDivElement>(560);
    const [hover, setHover] = useState<number | null>(null);
    const tableId = useId();
    const scale = useMemo<Scale>(() => {
        const w = Math.max(1, width - MARGIN.left - MARGIN.right);
        const h = height - MARGIN.top - MARGIN.bottom;
        const slot = w / Math.max(1, points.length);
        return {
            w, slot,
            x: (i) => MARGIN.left + slot * i + slot / 2,
            y: (rate) => MARGIN.top + h - (Math.max(0, Math.min(100, rate)) / 100) * h,
        };
    }, [width, height, points.length]);

    const newest = [...points].reverse().find((p) => p.rate !== null);
    const hovered = hover === null ? null : points[hover] ?? null;
    const card = hovered ? describe(hovered) : null;

    return (
        <div>
            <div ref={ref} className="relative select-none">
                <svg
                    width={width}
                    height={height}
                    role="img"
                    aria-label={`${title}. ${newest?.rate != null ? `Latest ${format(newest.rate)}.` : 'Nothing to plot yet.'}`}
                    aria-describedby={tableId}
                    className="block overflow-visible"
                    onMouseMove={(e) => {
                        const rect = e.currentTarget.getBoundingClientRect();
                        setHover(indexAt(e.clientX - rect.left, MARGIN.left, scale.w, points.length));
                    }}
                    onMouseLeave={() => setHover(null)}
                >
                    <Axes points={points} scale={scale} width={width} height={height} />
                    {hover !== null && (
                        <line x1={scale.x(hover)} x2={scale.x(hover)} y1={MARGIN.top} y2={scale.y(0)}
                            stroke="color-mix(in oklab, var(--color-foreground) 35%, transparent)" strokeWidth={1} strokeDasharray="2 3" />
                    )}
                    <Line points={points} scale={scale} color={color} format={format} width={width} />
                    {hover !== null && hovered?.rate != null && <Dot x={scale.x(hover)} y={scale.y(hovered.rate)} color={color} />}
                </svg>
                {card && hover !== null && (
                    <HoverCard left={scale.x(hover)} width={width} title={card.title} headline={card.headline} rows={card.rows} />
                )}
            </div>
            <RateTable id={tableId} title={title} points={points} describe={describe} />
        </div>
    );
}

function Axes<P extends RatePoint>({ points, scale, width, height }: {
    points: P[]; scale: Scale; width: number; height: number;
}) {
    const labels = labelIndexes(points.length, Math.max(3, Math.floor(scale.w / 72)));
    const narrow = scale.slot < 40;
    return (
        <g>
            {TICKS.map((t) => (
                <g key={t}>
                    {t > 0 && (
                        <line x1={MARGIN.left} x2={width - MARGIN.right} y1={scale.y(t)} y2={scale.y(t)}
                            stroke={GRID} strokeWidth={1} shapeRendering="crispEdges" />
                    )}
                    <text x={MARGIN.left - 8} y={scale.y(t)} dy="0.32em" textAnchor="end"
                        fontSize={10} fill={INK_MUTED} className="tabular-nums">{t}%</text>
                </g>
            ))}
            <line x1={MARGIN.left} x2={width - MARGIN.right} y1={scale.y(0)} y2={scale.y(0)}
                stroke="color-mix(in oklab, var(--color-foreground) 28%, transparent)" strokeWidth={1} shapeRendering="crispEdges" />
            {labels.map((i) => (
                <text key={points[i]!.date} x={scale.x(i)} y={height - 6}
                    textAnchor={narrow && i === points.length - 1 ? 'end' : narrow && i === 0 ? 'start' : 'middle'}
                    fontSize={10} fill={INK_MUTED} className="tabular-nums">
                    {shortDate(points[i]!.date)}
                </text>
            ))}
        </g>
    );
}

function Line<P extends RatePoint>({ points, scale, color, format, width }: {
    points: P[]; scale: Scale; color: string; format: (rate: number) => string; width: number;
}) {
    const runs = unbrokenRuns(points.map((p) => p.rate));
    const at = (i: number) => ({ x: scale.x(i), y: scale.y(points[i]!.rate ?? 0) });
    const lastRun = runs[runs.length - 1];
    const last = lastRun ? lastRun[lastRun.length - 1]! : null;
    const before = lastRun && lastRun.length > 1 ? lastRun[lastRun.length - 2]! : null;
    const falling = last !== null && before !== null && (points[before]!.rate ?? 0) > (points[last]!.rate ?? 0);
    return (
        <g>
            {runs.map((run) => (run.length > 1
                ? <path key={run[0]} d={smoothPath(run.map(at))} fill="none" stroke={color}
                    strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
                : <Dot key={run[0]} {...at(run[0]!)} color={color} />))}
            {last !== null && (
                <EndValue {...at(last)} color={color} width={width} below={falling} floor={scale.y(0)}
                    label={format(points[last]!.rate ?? 0)} />
            )}
        </g>
    );
}

function EndValue({ x, y, color, width, label, below, floor }: {
    x: number; y: number; color: string; width: number; label: string; below: boolean; floor: number;
}) {
    const under = y - 14 < MARGIN.top || (below && y + 22 < floor);
    const tucked = x + 18 > width;
    return (
        <g>
            <Dot x={x} y={y} color={color} />
            <text x={tucked ? x + 6 : x} y={under ? y + 18 : y - 10} textAnchor={tucked ? 'end' : 'middle'}
                fontSize={11} fontWeight={500} fill={INK} stroke={CARD} strokeWidth={3} paintOrder="stroke"
                className="tabular-nums">
                {label}
            </text>
        </g>
    );
}

function Dot({ x, y, color, r = 4 }: { x: number; y: number; color: string; r?: number }) {
    return <circle cx={x} cy={y} r={r} fill={color} stroke={CARD} strokeWidth={2} />;
}

// sr-only goes on a wrapper: a table grows to fit its rows and widened the page on phones.
function RateTable<P extends RatePoint>({ id, title, points, describe }: {
    id: string; title: string; points: P[]; describe: (point: P) => RateCard;
}) {
    const cards = points.map(describe);
    return (
        <div className="sr-only">
            <table id={id}>
                <caption>{title}</caption>
                <thead>
                    <tr><th>Period</th><th>Rate</th>{cards[0]?.rows.map((r) => <th key={r.label}>{r.label}</th>)}</tr>
                </thead>
                <tbody>
                    {cards.map((card, i) => (
                        <tr key={points[i]!.date}>
                            <td>{card.title}</td><td>{card.headline}</td>
                            {card.rows.map((r) => <td key={r.label}>{r.value}</td>)}
                        </tr>
                    ))}
                </tbody>
            </table>
        </div>
    );
}
