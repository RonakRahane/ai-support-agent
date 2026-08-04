'use client';

import { useState } from 'react';

export interface Part {
    key: string;
    label: string;
    count: number;
    color: string;
}

export function Composition({ parts, total, unit, empty }: {
    parts: Part[];
    total: number;
    unit: string;
    empty: string;
}) {
    const [active, setActive] = useState<string | null>(null);
    const shown = parts.filter((p) => p.count > 0);
    if (total <= 0 || shown.length === 0) return <p className="text-[13px] text-muted py-8 text-center">{empty}</p>;
    return (
        <div onMouseLeave={() => setActive(null)}>
            <p className="text-[20px] sm:text-[28px] font-medium leading-none tabular-nums text-foreground">{total.toLocaleString()}</p>
            <p className="text-[11px] text-muted mt-1 mb-4">{unit} in this range</p>
            <div className="flex h-[10px] w-full gap-[2px] rounded-full overflow-hidden" role="img"
                aria-label={shown.map((p) => `${p.label} ${p.count}`).join(', ')}>
                {shown.map((p) => (
                    <div key={p.key} className="h-full first:rounded-l-full last:rounded-r-full transition-[flex-grow] duration-300"
                        style={{
                            flexGrow: p.count, flexBasis: 0,
                            background: active && active !== p.key
                                ? `color-mix(in oklab, ${p.color} 45%, var(--color-surface))`
                                : p.color,
                        }}
                        onMouseEnter={() => setActive(p.key)} />
                ))}
            </div>
            <ul className="mt-4 divide-y divide-ghost">
                {shown.map((p) => {
                    const share = (p.count / total) * 100;
                    return (
                        <li key={p.key}
                            className={`flex items-center justify-between gap-4 py-2 text-[13px] ${active && active !== p.key ? 'text-muted' : 'text-foreground'}`}
                            onMouseEnter={() => setActive(p.key)}>
                            <span className="flex items-center gap-2.5 min-w-0">
                                <span className="inline-block h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: p.color }} aria-hidden />
                                <span className="truncate">{p.label}</span>
                            </span>
                            <span className="tabular-nums shrink-0">
                                <span className="font-medium">{p.count.toLocaleString()}</span>
                                <span className="text-muted ml-2 inline-block w-12 text-right">{share.toFixed(1)}%</span>
                            </span>
                        </li>
                    );
                })}
            </ul>
        </div>
    );
}
