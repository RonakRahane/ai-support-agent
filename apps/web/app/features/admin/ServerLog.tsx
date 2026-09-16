'use client';

// The log buffer lives in memory: it empties on restart and each replica keeps its own.

import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, RotateCw } from '../../components/glyphs';

import { Button } from '@repo/ui/button';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Input } from '@repo/ui/field';
import { Loading } from '@repo/ui/spinner';
import { errorMessage, type ServerLog as ServerLogData } from '../../lib/api';
import { useApi } from '../../lib/useApi';
import { createLatestGuard } from '../testing/latest';

type Level = 'INFO' | 'WARNING' | 'ERROR';

const LEVEL_CLASS: Record<string, string> = {
    INFO: 'text-muted',
    WARNING: 'text-warning',
    ERROR: 'text-danger',
    CRITICAL: 'text-danger font-semibold',
};

function stamp(at: number): string {
    return new Date(at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export function ServerLog() {
    const api = useApi();
    const [data, setData] = useState<ServerLogData | null>(null);
    const [level, setLevel] = useState<Level>('WARNING');
    const [contains, setContains] = useState('');
    const [error, setError] = useState<string | null>(null);
    const [loading, setLoading] = useState(true);

    const guard = useRef(createLatestGuard()).current;
    const load = (fresh = false) => {
        const current = guard.begin();
        setLoading(true);
        setError(null);
        api.getServerLog(level, 200, contains.trim(), { fresh })
            .then((next) => { if (current()) setData(next); })
            .catch((err) => { if (current()) setError(errorMessage(err)); })
            .finally(() => { if (current()) setLoading(false); });
    };

    useEffect(() => load(), [level]); // eslint-disable-line react-hooks/exhaustive-deps

    return (
        <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                    {(['WARNING', 'ERROR', 'INFO'] as Level[]).map((l) => (
                        <button
                            key={l}
                            onClick={() => setLevel(l)}
                            className={`px-2.5 py-1 rounded-lg text-[11px] font-medium border transition-colors ${level === l
                                ? 'bg-surface-hover text-foreground border-subtle'
                                : 'bg-surface text-muted border-ghost hover:text-foreground'}`}
                        >
                            {l === 'INFO' ? 'Everything' : l === 'WARNING' ? 'Warnings and up' : 'Errors only'}
                        </button>
                    ))}
                    <form onSubmit={(e) => { e.preventDefault(); load(); }} className="flex items-center gap-1.5">
                        <Input
                            className="w-56"
                            value={contains}
                            onChange={(e) => setContains(e.target.value)}
                            placeholder="filter, e.g. req_ id or search_kb"
                            aria-label="Filter log lines by text"
                            inputClassName="font-mono text-[11px]"
                        />
                    </form>
                </div>
                <Button size="sm" onClick={() => load(true)} loading={loading} icon={<RotateCw size={13} />}>Refresh</Button>
            </div>

            {data ? (
                <p className="text-[11px] text-muted">
                    This server process, started {new Date(data.process_started_at * 1000).toLocaleString()}. Keeps the newest{' '}
                    {data.capacity.toLocaleString()} lines and clears on restart; each replica keeps its own.
                </p>
            ) : null}

            {error ? <ErrorState icon={<AlertTriangle size={15} />} message={error} onRetry={load} /> : null}
            {!error && data === null ? <Loading size={18} pad="py-8" className="text-xs" /> : null}
            {!error && data && data.lines.length === 0 ? (
                <EmptyState title="Nothing at this level" description="No log line at this level has been written since the process started." />
            ) : null}

            {data && data.lines.length > 0 ? (
                <ol className="max-h-[420px] overflow-auto rounded-lg border border-ghost bg-base/40 font-mono text-[11px] leading-relaxed">
                    {data.lines.map((line, i) => (
                        <li key={`${line.at}-${i}`} className="flex gap-2 border-b border-ghost/60 px-2.5 py-1 last:border-0">
                            <span className="shrink-0 tabular-nums text-muted">{stamp(line.at)}</span>
                            <span className={`w-[68px] shrink-0 ${LEVEL_CLASS[line.level] ?? 'text-muted'}`}>{line.level}</span>
                            <span className="shrink-0 text-muted/80">{line.logger.replace(/^app\./, '')}</span>
                            <span className="min-w-0 break-words text-foreground">{line.message}</span>
                            {line.request_id ? <span className="ml-auto shrink-0 text-muted/70">{line.request_id}</span> : null}
                        </li>
                    ))}
                </ol>
            ) : null}
        </div>
    );
}
