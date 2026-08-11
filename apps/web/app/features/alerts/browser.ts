// Each part fails quietly; the tab title and badge still show the count.

import type { AlertCopy } from './ticketAlerts';

export type NotifyPermission = NotificationPermission | 'unsupported';

export function notificationPermission(): NotifyPermission {
    return typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported';
}

// Call only from a click: browsers ignore or penalise permission prompts nobody asked for.
export async function askNotificationPermission(): Promise<NotifyPermission> {
    if (notificationPermission() === 'unsupported') return 'unsupported';
    try {
        return await Notification.requestPermission();
    } catch {
        return notificationPermission();
    }
}

export function notify(copy: AlertCopy, onOpen: () => void): void {
    if (notificationPermission() !== 'granted') return;
    try {
        const shown = new Notification(copy.title, { body: copy.body, tag: copy.tag, requireInteraction: copy.urgent });
        shown.onclick = () => {
            window.focus();
            onOpen();
            shown.close();
        };
    } catch {
        // Android Chrome shows notifications only from a service worker.
    }
}

let audio: AudioContext | null = null;

// Audio first started in a click keeps working in a hidden tab; one started without a click may stay silent.
export function chime(): void {
    try {
        if (typeof window === 'undefined' || typeof window.AudioContext === 'undefined') return;
        audio ??= new window.AudioContext();
        const context = audio;
        if (context.state === 'suspended') void context.resume().catch(() => undefined);
        const start = context.currentTime + 0.02;
        [659.25, 987.77].forEach((frequency, index) => {
            const at = start + index * 0.16;
            const tone = context.createOscillator();
            const gain = context.createGain();
            tone.type = 'sine';
            tone.frequency.value = frequency;
            gain.gain.setValueAtTime(0.0001, at);
            gain.gain.exponentialRampToValueAtTime(0.06, at + 0.02);
            gain.gain.exponentialRampToValueAtTime(0.0001, at + 0.45);
            tone.connect(gain).connect(context.destination);
            tone.start(at);
            tone.stop(at + 0.5);
        });
    } catch {
        // No audio output or audio blocked.
    }
}
