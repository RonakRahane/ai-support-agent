export type Unauthorized = 'signed_out' | 'rejected';
const unauthorizedListeners = new Set<(reason: Unauthorized) => void>();

export function onUnauthorized(listener: (reason: Unauthorized) => void): () => void {
    unauthorizedListeners.add(listener);
    return () => { unauthorizedListeners.delete(listener); };
}

export function unauthorized(reason: Unauthorized): void {
    for (const listener of unauthorizedListeners) listener(reason);
}
