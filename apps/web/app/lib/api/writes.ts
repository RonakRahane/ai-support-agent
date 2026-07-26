export interface WriteEvent {
    path: string;
    dropped: readonly string[];
}

const listeners = new Set<(event: WriteEvent) => void>();

export function onWrite(listener: (event: WriteEvent) => void): () => void {
    listeners.add(listener);
    return () => { listeners.delete(listener); };
}

export function announceWrite(event: WriteEvent): void {
    for (const listener of [...listeners]) {
        try {
            listener(event);
        } catch (err) {
            console.error('A write listener failed:', err);
        }
    }
}

export function touches(event: WriteEvent, prefix: string): boolean {
    return event.dropped.some((dropped) => prefix.startsWith(dropped) || dropped.startsWith(prefix));
}

export function clearWriteListeners(): void {
    listeners.clear();
}
