'use client';

// The checklist reads all time and all traffic, so the merchant's own playground tests count.

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAuth } from '@clerk/nextjs';

import { errorMessage } from '../../lib/api';
import { answerFacts, type AnswerFacts, type SourceFact } from './steps';
import { failed, loaded, PENDING, type Read } from './status';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';

export interface OnboardingReads {
    knowledge: Read<readonly SourceFact[]>;
    activity: Read<AnswerFacts>;
    reload: () => void;
    refreshing: boolean;
}

export function useOnboarding(agentId: string | null): OnboardingReads {
    const { isLoaded } = useAuth();
    const api = useApi();

    const [knowledge, setKnowledge] = useState<Read<readonly SourceFact[]>>(PENDING);
    const [activity, setActivity] = useState<Read<AnswerFacts>>(PENDING);
    const [refreshing, setRefreshing] = useState(false);
    const latest = useRef(createLatestGuard());
    const shownFor = useRef<string | null>(null);

    const load = useCallback(async (fresh = false) => {
        if (!isLoaded) return;
        if (!agentId) {
            setKnowledge(PENDING);
            setActivity(PENDING);
            return;
        }
        const isCurrent = latest.current.begin();
        // Switching agents does not remount this page, so reset: another agent's facts are wrong, not stale.
        if (agentId !== shownFor.current) {
            shownFor.current = agentId;
            setKnowledge(PENDING);
            setActivity(PENDING);
        }
        setRefreshing(true);
        const [sources, snapshot] = await Promise.allSettled([
            api.listDocuments(agentId, { fresh }),
            api.getAnalytics(0, agentId, { fresh, traffic: 'all' }),
        ]);
        if (!isCurrent()) return;
        setKnowledge(sources.status === 'fulfilled'
            ? loaded(sources.value)
            : failed(errorMessage(sources.reason)));
        setActivity(snapshot.status === 'fulfilled'
            ? loaded(answerFacts(snapshot.value))
            : failed(errorMessage(snapshot.reason)));
        setRefreshing(false);
    }, [api, agentId, isLoaded]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load(true); }, { watch: ['/api/v1/documents'], onReturn: true });

    return { knowledge, activity, reload: () => void load(true), refreshing };
}
