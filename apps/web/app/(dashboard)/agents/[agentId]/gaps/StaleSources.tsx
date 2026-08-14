'use client';

import { useCallback, useEffect, useState } from 'react';
import { CalendarClock } from '../../../../components/glyphs';
import { Card } from '@repo/ui/card';

import {
    errorMessage,
    type StaleSourcesResponse,
} from '../../../../lib/api';
import { useApi } from '../../../../lib/useApi';

export function StaleSources({ agentId }: { agentId: string | null }) {
    const api = useApi();

    const [data, setData] = useState<StaleSourcesResponse | null>(null);
    const [error, setError] = useState<string | null>(null);

    const load = useCallback(async () => {
        if (!agentId) return;
        setError(null);
        try {
            setData(await api.listStaleSources(agentId));
        } catch (err) {
            setError(errorMessage(err));
            setData(null);
        }
    }, [api, agentId]);

    useEffect(() => { load(); }, [load]);

    if (error) {
        return (
            <p className="text-[12px] text-muted">
                Ageing documents could not be checked: {error}
            </p>
        );
    }

    if (!data || data.stale_sources.length === 0) return null;

    return (
        <Card padding="md">
            <div className="flex items-center gap-2">
                <CalendarClock size={14} className="text-warning" />
                <h2 className="text-[13px] font-semibold text-foreground">
                    Ageing documents your agent still relies on
                </h2>
            </div>
            <p className="text-[12px] text-muted mt-1 leading-relaxed">
                Each of these answered at least {data.heavy_citations} customer questions
                in the last {data.citation_window_days} days and has not been re-indexed
                in over {data.stale_after_days} days. Check they are still accurate.
            </p>

            <ul className="mt-4 space-y-2">
                {data.stale_sources.map((source) => (
                    <li
                        key={source.source_id}
                        className="flex items-baseline justify-between gap-4 border-l-2 border-warning/40 pl-3"
                    >
                        <span className="text-[13px] text-foreground truncate">{source.title}</span>
                        <span className="text-[11px] text-muted shrink-0 font-mono">
                            {source.citations} answers · {source.days_since_indexed}d old
                        </span>
                    </li>
                ))}
            </ul>
        </Card>
    );
}
