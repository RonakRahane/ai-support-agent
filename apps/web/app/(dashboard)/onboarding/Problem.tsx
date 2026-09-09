'use client';

import { AlertTriangle } from '../../components/glyphs';

export function Problem({ message }: { message: string }) {
    return (
        <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-danger/20 bg-danger/10 p-3 text-[11px] leading-relaxed text-danger"
        >
            <AlertTriangle size={13} className="mt-0.5 shrink-0" />
            <span>{message}</span>
        </div>
    );
}
