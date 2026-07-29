'use client';

// Critical notices cannot be dismissed; a failed read shows nothing.

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Info, X } from '../glyphs';

import { IconButton } from '@repo/ui/icon-button';
import type { PlatformNotice } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

const TONE: Record<PlatformNotice['level'], { wrap: string; icon: string }> = {
    info: { wrap: 'border-ghost bg-card text-foreground', icon: 'text-muted' },
    warning: { wrap: 'border-warning/30 bg-warning/10 text-foreground', icon: 'text-warning' },
    critical: { wrap: 'border-danger/30 bg-danger/10 text-foreground', icon: 'text-danger' },
};

function dismissKey(id: string): string {
    return `platform_notice_dismissed_${id}`;
}

export function PlatformNoticeBar() {
    const api = useApi();
    const [notice, setNotice] = useState<PlatformNotice | null>(null);
    // The id dismissed, not a flag: a new notice must show even when the one before it was dismissed.
    const [dismissedId, setDismissedId] = useState<string | null>(null);

    // A failed re-read keeps what is shown; only an answer of "no notice" takes a retired one down.
    const load = useCallback(async (fresh = false) => {
        let next: PlatformNotice | null;
        try { next = await api.getNotice({ fresh }); } catch { return; }
        setNotice(next);
        if (!next) return;
        try {
            if (localStorage.getItem(dismissKey(next.id)) === '1') setDismissedId(next.id);
        } catch { /* storage may throw (private window); a notice that fails the check is shown */}
    }, [api]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/notice'], poll: true });

    if (!notice || dismissedId === notice.id) return null;

    const tone = TONE[notice.level] ?? TONE.info;
    const canDismiss = notice.level !== 'critical';

    return (
        <div className="mx-auto w-full max-w-[1400px] px-4 pt-4 md:px-8">
            <div
                role="status"
                className={`flex items-center gap-2.5 rounded-xl border py-1.5 pl-3.5 pr-1.5 ${tone.wrap}`}
            >
                {notice.level === 'info'
                    ? <Info size={14} className={`shrink-0 ${tone.icon}`} aria-hidden />
                    : <AlertTriangle size={14} className={`shrink-0 ${tone.icon}`} aria-hidden />}
                <p className="min-w-0 flex-1 text-[13px] leading-relaxed">{notice.message}</p>
                {canDismiss && (
                    <IconButton
                        label="Dismiss this notice"
                        icon={<X size={14} />}
                        onClick={() => {
                            setDismissedId(notice.id);
                            try { localStorage.setItem(dismissKey(notice.id), '1'); } catch { /* storage unavailable: the dismissal lasts this session only */}
                        }}
                    />
                )}
            </div>
        </div>
    );
}
