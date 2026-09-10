'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { alreadyGone, exitDelay, nextAfter } from './rows';

export interface RowDeleteFlow {
    target: string | null;
    ask: (id: string) => void;
    cancel: () => void;
    confirm: () => Promise<void>;
    leaving: ReadonlySet<string>;
}

export interface RowDeleteHandlers {
    onDeleted?: (id: string) => void;
    onRemoved: (id: string) => void;
    handOver?: { selected: string | null; ids: readonly string[]; select: (id: string | null) => void };
}

function prefersReducedMotion(): boolean {
    return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
}

export function useRowDelete(remove: (id: string) => Promise<unknown>, handlers: RowDeleteHandlers): RowDeleteFlow {
    const [target, setTarget] = useState<string | null>(null);
    const [leaving, setLeaving] = useState<ReadonlySet<string>>(() => new Set());
    const latest = useRef(handlers);
    latest.current = handlers;
    const timers = useRef<number[]>([]);
    useEffect(() => () => { timers.current.forEach((timer) => window.clearTimeout(timer)); }, []);

    const confirm = useCallback(async () => {
        const id = target;
        if (!id) return;
        try {
            await remove(id);
        } catch (err) {
            if (!alreadyGone(err)) throw err;
        }
        const { handOver, onDeleted } = latest.current;
        if (handOver && handOver.selected === id) handOver.select(nextAfter(handOver.ids, id));
        onDeleted?.(id);
        setLeaving((current) => new Set(current).add(id));
        timers.current.push(window.setTimeout(() => {
            latest.current.onRemoved(id);
            setLeaving((current) => {
                const next = new Set(current);
                next.delete(id);
                return next;
            });
        }, exitDelay(prefersReducedMotion())));
    }, [remove, target]);

    const cancel = useCallback(() => setTarget(null), []);

    return { target, ask: setTarget, cancel, confirm, leaving };
}
