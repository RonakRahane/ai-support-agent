'use client';

// Timed re-reads skip the cache and keep what is drawn if they fail; hidden tabs skip the timer.

import { useEffect, useRef } from 'react';
import { onWrite, touches, type WriteEvent } from './api/writes';

export const LIVE_INTERVAL_MS = 30_000;

// focus and visibilitychange both fire on a single return to the tab, so returns are coalesced.
const RETURN_COALESCE_MS = 1_000;

export type LiveReason = 'write' | 'tick' | 'return';

type Beat = (reason: 'tick' | 'return') => void;

export interface HeartbeatEnv {
    visible: () => boolean;
    now: () => number;
    setInterval: (fn: () => void, ms: number) => unknown;
    clearInterval: (handle: unknown) => void;
    listenForReturn: (fn: () => void) => () => void;
}

export function createHeartbeat(env: HeartbeatEnv, intervalMs = LIVE_INTERVAL_MS) {
    const beats = new Map<Beat, boolean>();
    let timer: unknown = null;
    let stopListening: (() => void) | null = null;
    let lastReturn = Number.NEGATIVE_INFINITY;

    const fire = (reason: 'tick' | 'return', visible = true) => {
        for (const [beat, background] of [...beats]) {
            if (visible || background) beat(reason);
        }
    };
    const arm = () => {
        if (timer !== null) env.clearInterval(timer);
        timer = env.setInterval(() => fire('tick', env.visible()), intervalMs);
    };
    const returned = () => {
        if (!env.visible()) return;
        const now = env.now();
        if (now - lastReturn < RETURN_COALESCE_MS) return;
        lastReturn = now;
        fire('return');
        arm();
    };

    return {
        join(beat: Beat, { background = false }: { background?: boolean } = {}): () => void {
            beats.set(beat, background);
            if (beats.size === 1) {
                arm();
                stopListening = env.listenForReturn(returned);
            }
            return () => {
                beats.delete(beat);
                if (beats.size > 0) return;
                if (timer !== null) env.clearInterval(timer);
                timer = null;
                stopListening?.();
                stopListening = null;
            };
        },
        size: () => beats.size,
    };
}

let shared: ReturnType<typeof createHeartbeat> | null = null;

function heartbeat() {
    shared ??= createHeartbeat({
        visible: () => document.visibilityState === 'visible',
        now: () => Date.now(),
        setInterval: (fn, ms) => window.setInterval(fn, ms),
        clearInterval: (handle) => window.clearInterval(handle as number),
        listenForReturn: (fn) => {
            document.addEventListener('visibilitychange', fn);
            window.addEventListener('focus', fn);
            return () => {
                document.removeEventListener('visibilitychange', fn);
                window.removeEventListener('focus', fn);
            };
        },
    });
    return shared;
}

export interface LiveOptions {
    watch?: readonly string[] | ((event: WriteEvent) => boolean);
    poll?: boolean;
    onReturn?: boolean;
    background?: boolean;
}

export function watches(watch: LiveOptions['watch'], event: WriteEvent): boolean {
    if (!watch) return false;
    if (typeof watch === 'function') return watch(event);
    return watch.some((prefix) => touches(event, prefix));
}

export function useLiveRefresh(
    refresh: (reason: LiveReason) => void,
    { watch, poll = false, onReturn = poll, background = false }: LiveOptions = {},
): void {
    const latest = useRef(refresh);
    latest.current = refresh;
    const watching = useRef(watch);
    watching.current = watch;
    const watchKey = watch === undefined ? '' : typeof watch === 'function' ? 'fn' : watch.join('|');

    useEffect(() => {
        if (!watchKey) return;
        return onWrite((event) => {
            if (watches(watching.current, event)) latest.current('write');
        });
    }, [watchKey]);

    useEffect(() => {
        if (!poll && !onReturn) return;
        if (typeof document === 'undefined') return;
        return heartbeat().join((reason) => {
            if (reason === 'tick' && !poll) return;
            latest.current(reason);
        }, { background: poll && background });
    }, [poll, onReturn, background]);
}

// Lands a background re-read only if the view is still idle and on the same key, so the person's edits win.
export function useQuietReread<T>(
    key: string | null,
    read: (key: string) => Promise<T>,
    land: (value: T) => void,
    idle: () => boolean,
    options: Pick<LiveOptions, 'poll' | 'onReturn' | 'watch'>,
): void {
    const latest = useRef({ key, land, idle });
    latest.current = { key, land, idle };

    useLiveRefresh(() => {
        const asked = latest.current.key;
        if (asked === null || !latest.current.idle()) return;
        read(asked).then((value) => {
            if (latest.current.key === asked && latest.current.idle()) latest.current.land(value);
        }, () => {});
    }, options);
}
