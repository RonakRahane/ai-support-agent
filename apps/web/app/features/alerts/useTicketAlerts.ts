'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

import type { NavCounts } from '../../lib/api';
import { agentPath } from '../../components/layout/agentRoute';
import { ticketHref } from '../activity/tabs';
import { readMarks, writeMarks } from './alertStore';
import { chime, notify } from './browser';
import { alertCopy, step, titleWithCount } from './ticketAlerts';

interface TicketAlertsInput {
    agentId: string | null;
    agentName: string | null;
    counts: NavCounts | null;
    onActivity: boolean;
    alertsOn: boolean;
}

export function useTicketAlerts({ agentId, agentName, counts, onActivity, alertsOn }: TicketAlertsInput): void {
    const router = useRouter();
    const [unseen, setUnseen] = useState(0);

    useEffect(() => {
        if (!agentId || !counts) {
            setUnseen(0);
            return;
        }
        const visible = document.visibilityState === 'visible';
        // Marks are re-read and saved each time, so a re-run or a second tab stays quiet.
        const result = step(readMarks(), counts.latest_tickets ?? [], { visible, onActivity, alertsOn });
        writeMarks(result.marks);
        setUnseen(result.unseen);
        if (result.alert.length === 0) return;
        const copy = alertCopy(result.alert, agentName);
        chime();
        notify(copy, () => router.push(
            result.alert.length === 1 || copy.urgent ? ticketHref(agentId, copy.open) : agentPath(agentId, 'activity'),
        ));
    }, [agentId, agentName, counts, onActivity, alertsOn, router]);

    useTitleCount(unseen);
}

// Next rewrites the title on every navigation, so the prefix is put back whenever the title changes.
function useTitleCount(count: number): void {
    useEffect(() => {
        const apply = () => {
            const next = titleWithCount(document.title, count);
            if (next !== document.title) document.title = next;
        };
        apply();
        if (count === 0) return;
        const observer = new MutationObserver(apply);
        observer.observe(document.head, { childList: true, subtree: true, characterData: true });
        return () => {
            observer.disconnect();
            document.title = titleWithCount(document.title, 0);
        };
    }, [count]);
}
