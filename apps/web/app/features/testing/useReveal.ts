'use client';

import { useEffect, useRef, useState } from 'react';

export const REVEAL_MS = 450;

export function charsPerFrame(remaining: number): number {
    return Math.max(2, Math.ceil(remaining / (REVEAL_MS / 16)));
}

export function commonPrefixLength(a: string, b: string): number {
    const n = Math.min(a.length, b.length);
    let i = 0;
    while (i < n && a.charCodeAt(i) === b.charCodeAt(i)) i++;
    return i;
}

export function useReveal(target: string, animate: boolean): string {
    const [shown, setShown] = useState(animate ? '' : target);
    const shownRef = useRef(shown);
    shownRef.current = shown;

    useEffect(() => {
        if (!animate) {
            if (shownRef.current !== target) setShown(target);
            return;
        }
        let frame = 0;
        // Rate fixed on arrival; recomputing it every frame would never quite reach the end.
        const start = shownRef.current;
        const resumeFrom = target.startsWith(start) ? start.length : commonPrefixLength(start, target);
        const rate = charsPerFrame(target.length - resumeFrom);
        const step = () => {
            const current = shownRef.current;
            const from = target.startsWith(current) ? current : target.slice(0, commonPrefixLength(current, target));
            if (from.length >= target.length) {
                if (current !== target) setShown(target);
                return;
            }
            const next = target.slice(0, from.length + rate);
            shownRef.current = next;
            setShown(next);
            frame = requestAnimationFrame(step);
        };
        frame = requestAnimationFrame(step);
        return () => cancelAnimationFrame(frame);
    }, [target, animate]);

    return shown;
}
