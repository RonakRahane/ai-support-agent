'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAgent } from '../../components/layout/AgentContext';
import {
    errorMessage,
    type TraceDetail,
    type TraceSummary,
} from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { useLiveRefresh } from '../../lib/useLiveRefresh';

export function useTraces(initial: TraceSummary[] | null = null) {
    const { activeAgentId } = useAgent();
    const api = useApi();

    const [traces, setTraces] = useState<TraceSummary[]>(initial ?? []);
    const [selectedId, setSelectedId] = useState<string | null>(initial?.[0]?.trace_id ?? null);
    const [detail, setDetail] = useState<TraceDetail | null>(null);
    const [loadingList, setLoadingList] = useState(initial === null);
    const [loadingDetail, setLoadingDetail] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [listError, setListError] = useState<string | null>(null);
    const [listed, setListed] = useState(initial !== null);

    const drawn = useRef((initial?.length ?? 0) > 0);

    // Polls skip the read cache and keep the shown list if they fail.
    const loadTraces = useCallback(async (background = false) => {
        try {
            if (!background) { setListError(null); if (!drawn.current) setLoadingList(true); }
            const { traces } = await api.listTraces(50, activeAgentId, { fresh: background });
            setTraces(traces);
            setListError(null);
            setListed(true);
            drawn.current = traces.length > 0;
            const first = traces[0];
            if (first) setSelectedId((current) => current ?? first.trace_id);
            else setSelectedId(null);
        } catch (err) {
            if (!background) setListError(errorMessage(err));
        } finally {
            if (!background) setLoadingList(false);
        }
    }, [api, activeAgentId]);

    const seeded = useRef(initial !== null);
    useEffect(() => {
        if (seeded.current) { seeded.current = false; return; }
        loadTraces();
    }, [loadTraces]);
    useLiveRefresh(() => { void loadTraces(true); }, { watch: ['/api/v1/traces'], poll: true });

    useEffect(() => {
        if (!selectedId) {
            setDetail(null);
            return;
        }

        let cancelled = false;
        (async () => {
            try {
                setLoadingDetail(true);
                const data = await api.getTrace(selectedId);
                if (!cancelled) setDetail(data);
            } catch (err) {
                if (!cancelled) setError(errorMessage(err));
            } finally {
                if (!cancelled) setLoadingDetail(false);
            }
        })();

        return () => {
            cancelled = true;
        };
    }, [api, selectedId]);

    const remove = useCallback((traceId: string) => api.deleteTrace(traceId), [api]);
    const forget = useCallback((traceId: string) => {
        setTraces((current) => current.filter((trace) => trace.trace_id !== traceId));
    }, []);

    return {
        traces, selectedId, setSelectedId, detail, loadingList, loadingDetail, error,
        listError, listed, reload: () => loadTraces(), remove, forget,
    };
}
