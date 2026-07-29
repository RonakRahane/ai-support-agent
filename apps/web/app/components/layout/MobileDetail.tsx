'use client';

import { useCallback, useRef, useState } from 'react';
import { BackIcon } from '../icons';

function scroller(): HTMLElement | null {
    return document.querySelector('main');
}

export function useMobileDetail(initiallyOpen = false) {
    const [open, setOpen] = useState(initiallyOpen);
    const listTop = useRef(0);
    const anchor = useRef<HTMLDivElement>(null);

    const show = useCallback(() => {
        listTop.current = scroller()?.scrollTop ?? 0;
        setOpen(true);
        requestAnimationFrame(() => anchor.current?.scrollIntoView({ block: 'start' }));
    }, []);

    const back = useCallback(() => {
        setOpen(false);
        requestAnimationFrame(() => scroller()?.scrollTo({ top: listTop.current }));
    }, []);

    return {
        open,
        show,
        back,
        close: useCallback(() => setOpen(false), []),
        anchor,
        listClass: open ? 'max-lg:hidden' : '',
        detailClass: open ? '' : 'max-lg:hidden',
    };
}

export function BackToList({ label, onBack, anchor }: {
    label: string;
    onBack: () => void;
    anchor: React.RefObject<HTMLDivElement | null>;
}) {
    return (
        <div ref={anchor} className="scroll-mt-20 border-b lg:hidden">
            <button
                type="button"
                onClick={onBack}
                className="flex w-full items-center gap-1.5 px-4 py-3 text-left text-[13px] font-medium text-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60"
            >
                <BackIcon size={16} className="shrink-0" />
                {label}
            </button>
        </div>
    );
}
