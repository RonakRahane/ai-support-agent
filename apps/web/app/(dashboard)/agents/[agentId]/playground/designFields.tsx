'use client';

import type { WidgetDesign } from '@repo/widget-core/config';

export type Setter = <K extends keyof WidgetDesign>(key: K, value: WidgetDesign[K]) => void;

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
    return (
        <div className="space-y-1.5">
            <div className="flex items-baseline justify-between">
                <span className="text-[11px] font-medium text-muted uppercase tracking-wider">{label}</span>
                {hint ? <span className="text-[10px] text-muted font-mono">{hint}</span> : null}
            </div>
            {children}
        </div>
    );
}

export function Toggle({ label, on, onToggle }: { label: string; on: boolean; onToggle: () => void }) {
    return (
        <div className="flex items-center justify-between">
            <span className="text-[12px] text-muted">{label}</span>
            <button onClick={onToggle} aria-pressed={on} aria-label={label}
                className={`w-9 h-[18px] rounded-full transition-colors relative border ${on ? 'bg-button border-button' : 'bg-surface-hover border-ghost'}`}>
                <div className={`w-3.5 h-3.5 bg-button-text rounded-full absolute top-[1px] transition-transform shadow-sm ${on ? 'translate-x-[18px]' : 'translate-x-[2px]'}`} />
            </button>
        </div>
    );
}
