'use client';

import { useState } from 'react';
import { Loader2 } from './glyphs';

export function TypeToConfirm({ phrase, busy = false, onCancel, onConfirm }: {
    phrase: string; busy?: boolean; onCancel: () => void; onConfirm: () => void;
}) {
    const [typed, setTyped] = useState('');
    return (
        <div className="border-t border-ghost pt-3 space-y-2.5">
            <label className="block text-[12px] text-foreground">
                Type <span className="font-mono text-danger">{phrase}</span> to confirm.
            </label>
            <div className="flex flex-wrap items-center gap-2">
                <input
                    value={typed} onChange={(e) => setTyped(e.target.value)} autoFocus
                    aria-label={`Type ${phrase} to confirm`}
                    className="flex-1 min-w-[200px] px-3 py-2 rounded-xl border border-ghost bg-base text-xs text-foreground focus:outline-none focus:border-subtle"
                />
                <button onClick={onCancel} disabled={busy} className="px-3.5 py-2 rounded-xl border border-ghost text-xs font-medium text-muted hover:bg-surface-hover transition-colors disabled:opacity-50">
                    Cancel
                </button>
                <button
                    onClick={onConfirm} disabled={typed.trim() !== phrase || busy}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-danger/30 bg-danger/10 text-danger text-xs font-medium hover:bg-danger/20 transition-colors disabled:opacity-40"
                >
                    {busy && <Loader2 size={13} className="animate-spin" />}Delete permanently
                </button>
            </div>
        </div>
    );
}
