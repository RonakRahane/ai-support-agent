'use client';

// Saved in this browser; notification permission is asked only when it is turned on.

import { useEffect, useState } from 'react';
import { Button } from '@repo/ui/button';

import { Toggle } from '../agents/[agentId]/playground/designFields';
import { setAlertsOn, useAlertsOn } from '../../features/alerts/alertStore';
import {
    askNotificationPermission, chime, notificationPermission, type NotifyPermission,
} from '../../features/alerts/browser';

export function TicketAlerts() {
    const on = useAlertsOn();
    const [permission, setPermission] = useState<NotifyPermission | null>(null);

    useEffect(() => { setPermission(notificationPermission()); }, []);

    const ask = () => { void askNotificationPermission().then(setPermission); };

    const toggle = () => {
        if (on) {
            setAlertsOn(false);
            return;
        }
        setAlertsOn(true);
        // Played inside the click: browsers only allow later sounds once a click has started audio.
        chime();
        if (notificationPermission() === 'default') ask();
    };

    return (
        <div className="space-y-2">
            <Toggle label="Alert me when a ticket arrives" on={on} onToggle={toggle} />
            <p className="text-[11px] text-muted">
                A notification and a soft sound in this browser when a customer is handed to your team while the dashboard is open in another tab.
            </p>
            {on && <PermissionNote permission={permission} onAsk={ask} />}
        </div>
    );
}

function PermissionNote({ permission, onAsk }: { permission: NotifyPermission | null; onAsk: () => void }) {
    if (permission === 'denied') {
        return <p className="text-[11px] text-muted">This browser blocks notifications from this site, so you will only hear the sound.</p>;
    }
    if (permission === 'unsupported') {
        return <p className="text-[11px] text-muted">This browser cannot show notifications here, so you will only hear the sound.</p>;
    }
    if (permission === 'default') {
        return (
            <div className="flex items-center justify-between gap-3 border-t border-ghost pt-2">
                <p className="text-[11px] text-muted">Notifications are not allowed yet, so you will only hear the sound.</p>
                <Button size="sm" onClick={onAsk}>Allow notifications</Button>
            </div>
        );
    }
    return null;
}
