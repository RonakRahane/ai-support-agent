'use client';

// Every plan sees the suggested threshold; applying it needs a plan with fixing.

import { useCallback, useEffect, useRef, useState } from 'react';

import { errorMessage, type ThresholdSuggestion } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';
import { createLatestGuard } from '../testing/latest';

export interface ThresholdState {
    suggestion: ThresholdSuggestion | null;
    enabled: boolean;
    applied: { previous: number; value: number } | null;
    applying: boolean;
    error: string | null;
    apply: () => void;
}

export function useThreshold(agentId: string): ThresholdState {
    const api = useApi();
    const [suggestion, setSuggestion] = useState<ThresholdSuggestion | null>(null);
    const [enabled, setEnabled] = useState(false);
    const [applied, setApplied] = useState<ThresholdState['applied']>(null);
    const [applying, setApplying] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const guard = useRef(createLatestGuard()).current;

    const load = useCallback(async (fresh = false) => {
        const current = guard.begin();
        try {
            const next = await api.getThresholdSuggestion(agentId, { fresh });
            if (current()) setSuggestion(next);
        } catch {
            // Optional advice: a failed read keeps what is drawn.
        }
    }, [api, agentId, guard]);

    useEffect(() => {
        void load();
        api.listImprovementSuggestions(agentId)
            .then((list) => setEnabled(list.enabled === true))
            .catch(() => setEnabled(false));
    }, [api, agentId, load]);
    useLiveRefresh(() => { void load(true); }, { poll: true });

    const apply = useCallback(() => {
        if (!suggestion) return;
        setApplying(true);
        setError(null);
        api.applyThresholdSuggestion(agentId, suggestion.suggested)
            .then((result) => {
                guard.abandon();
                setApplied({ previous: result.previous, value: result.escalation_threshold });
                setSuggestion(result.suggestion);
                void load(true);
            })
            .catch((err: unknown) => setError(errorMessage(err)))
            .finally(() => setApplying(false));
    }, [api, agentId, suggestion, guard, load]);

    return { suggestion, enabled, applied, applying, error, apply };
}
