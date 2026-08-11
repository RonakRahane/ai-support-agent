// Storage can be blocked (private windows, strict settings), so every access falls back to memory.

import { useSyncExternalStore } from 'react';

import { parseMarks, type TicketMarks } from './ticketAlerts';

const SWITCH_KEY = 'sa_ticket_alerts';
const MARKS_KEY = 'sa_ticket_marks';

let memoryMarks: TicketMarks | null = null;
let memorySwitch = false;
const listeners = new Set<() => void>();

function storage(): Storage | null {
    try {
        return typeof window === 'undefined' ? null : window.localStorage;
    } catch {
        return null;
    }
}

function read(key: string): string | null {
    try {
        return storage()?.getItem(key) ?? null;
    } catch {
        return null;
    }
}

function write(key: string, value: string): void {
    try {
        storage()?.setItem(key, value);
    } catch {
        // Blocked or full: memory keeps it for this visit.
    }
}

// Read fresh on every call, not cached, so another tab's alert is not repeated here.
export function readMarks(): TicketMarks | null {
    return parseMarks(read(MARKS_KEY)) ?? memoryMarks;
}

export function writeMarks(marks: TicketMarks): void {
    memoryMarks = marks;
    write(MARKS_KEY, JSON.stringify(marks));
}

export function alertsOn(): boolean {
    const stored = read(SWITCH_KEY);
    return stored === null ? memorySwitch : stored === '1';
}

export function setAlertsOn(on: boolean): void {
    memorySwitch = on;
    write(SWITCH_KEY, on ? '1' : '0');
    for (const listener of [...listeners]) listener();
}

function subscribe(listener: () => void): () => void {
    listeners.add(listener);
    const fromOtherTab = (event: StorageEvent) => { if (event.key === SWITCH_KEY) listener(); };
    window.addEventListener('storage', fromOtherTab);
    return () => {
        listeners.delete(listener);
        window.removeEventListener('storage', fromOtherTab);
    };
}

export function useAlertsOn(): boolean {
    return useSyncExternalStore(subscribe, alertsOn, () => false);
}

export function resetAlertStoreForTests(): void {
    memoryMarks = null;
    memorySwitch = false;
    listeners.clear();
}
