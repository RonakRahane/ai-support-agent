'use client';

import { useCallback, useState } from 'react';
import { Button } from '@repo/ui/button';
import { Textarea } from '@repo/ui/field';

import { IngestionProgressLine } from '../../components/IngestionProgressLine';
import { agentPath } from '../../components/layout/agentRoute';
import { errorMessage } from '../../lib/api';
import { Problem } from './Problem';
import { StepLink } from './StepLink';
import { useApi } from '../../lib/useApi';

export function KnowledgeStep({ agentId, onIndexed }: {
    agentId: string;
    onIndexed: () => void;
}) {
    const api = useApi();
    const [text, setText] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [sourceId, setSourceId] = useState<string | null>(null);

    const submit = useCallback(async (event: React.FormEvent) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        setSourceId(null);
        try {
            const accepted = await api.createTextSource(agentId, 'Onboarding notes', text);
            setSourceId(accepted.source_id);
            setText('');
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setBusy(false);
        }
    }, [agentId, api, text]);

    const done = useCallback((ready: boolean) => { if (ready) onIndexed(); }, [onIndexed]);

    return (
        <form onSubmit={submit} className="space-y-2.5">
            <p className="text-[13px] leading-relaxed text-muted">
                Paste your shipping, returns or refund policy — whatever you retype most often.
                Indexing runs in the background: seconds for a paste, minutes for a long document.
            </p>
            <Textarea
                label="Something the agent should know"
                hint="Plain text. Files and crawled pages go through the Sources section."
                value={text}
                onChange={(event) => setText(event.target.value)}
                rows={5}
                placeholder="We ship within 2 business days…"
            />
            <div className="flex flex-wrap items-center gap-2">
                <Button type="submit" variant="primary" loading={busy} disabled={busy || text.trim().length === 0}>
                    Add this text
                </Button>
                <StepLink href={agentPath(agentId, 'sources')}>Upload a file or crawl a page</StepLink>
            </div>
            {error ? <Problem message={error} /> : null}
            {sourceId ? <IngestionProgressLine sourceId={sourceId} onDone={done} /> : null}
        </form>
    );
}
