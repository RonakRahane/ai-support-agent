'use client';

import { Fragment } from 'react';
import { singular } from './scale';

export interface RankedRow {
    key: string;
    count: number;
    color?: string;
    trailing?: string;
}

export function RankedBars({ rows, total, unit, empty, color, maxRows }: {
    rows: RankedRow[];
    total?: number;
    unit: string;
    empty: string;
    color?: string;
    maxRows?: number;
}) {
    if (rows.length === 0) return <p className="text-[13px] text-muted py-8 text-center">{empty}</p>;
    const shown = maxRows ? rows.slice(0, maxRows) : rows;
    const yardstick = total !== undefined && total > 0 ? total : Math.max(...rows.map((r) => r.count), 1);
    return (
        <div className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-3 items-center" role="list">
            {shown.map((r, i) => {
                const share = Math.max(0, Math.min(100, (r.count / yardstick) * 100));
                const fill = r.color ?? color ?? 'var(--chart-1)';
                return (
                    <Fragment key={`${i}-${r.key}`}>
                        <div className="min-w-0" role="listitem">
                            <div className="flex items-center gap-2.5 mb-1.5">
                                <span className="w-4 shrink-0 text-[10px] tabular-nums text-muted">{String(i + 1).padStart(2, '0')}</span>
                                <span className="truncate text-[13px] text-foreground" title={r.key}>{r.key}</span>
                            </div>
                            <div className="ml-[26px] h-[6px] rounded-full bg-ghost overflow-hidden">
                                <div className="h-full rounded-full" style={{ width: `${share}%`, background: fill, minWidth: r.count > 0 ? 3 : 0 }} />
                            </div>
                        </div>
                        <div className="text-right text-[12px] tabular-nums self-start pt-px">
                            <span className="text-foreground font-medium">{r.count.toLocaleString()}</span>
                            {unit ? <span className="text-muted"> {singular(unit, r.count)}</span> : null}
                            {r.trailing
                                ? <span className="block text-[11px] text-muted mt-0.5">{r.trailing}</span>
                                : total !== undefined
                                    ? <span className="block text-[11px] text-muted mt-0.5">{total ? ((r.count / total) * 100).toFixed(1) : '0.0'}%</span>
                                    : null}
                        </div>
                    </Fragment>
                );
            })}
            {maxRows && rows.length > maxRows && (
                <p className="col-span-2 text-[11px] text-muted">and {rows.length - maxRows} more</p>
            )}
        </div>
    );
}
