'use client';

import { useState, type ReactNode } from 'react';
import { ChevronDown } from './glyphs';

export interface CollapsibleSectionProps {
    title: string;
    summary?: string;
    defaultOpen?: boolean;
    children: ReactNode;
    className?: string;
}

export function CollapsibleSection({
    title,
    summary,
    defaultOpen = false,
    children,
    className = '',
}: CollapsibleSectionProps) {
    const [open, setOpen] = useState(defaultOpen);

    return (
        <div className={`rounded-xl border border-ghost bg-surface/40 ${className}`}>
            <button
                type="button"
                aria-expanded={open}
                onClick={() => setOpen((prev) => !prev)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left transition-colors hover:bg-surface-hover/60 rounded-xl"
            >
                <div className="min-w-0">
                    <span className="text-[13px] font-medium text-foreground">{title}</span>
                    {summary && (
                        <span className="ml-2 text-[12px] text-muted">{summary}</span>
                    )}
                </div>
                <ChevronDown
                    size={15}
                    className={`shrink-0 text-muted transition-transform duration-150 ${open ? 'rotate-180' : ''}`}
                />
            </button>
            {open && (
                <div className="border-t border-ghost px-4 py-4">
                    {children}
                </div>
            )}
        </div>
    );
}

