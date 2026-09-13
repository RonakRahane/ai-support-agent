'use client';

// Fractions of a credit are allowed; a source's total is rounded up once.

import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, Check } from '../../components/glyphs';
import { Button } from '@repo/ui/button';
import { ErrorState } from '@repo/ui/error-state';
import { Input } from '@repo/ui/field';
import { Loading } from '@repo/ui/spinner';
import { validCreditPrice as validPrice } from '../knowledge/prices';
import { errorMessage, type KnowledgePrices as Prices } from '../../lib/api';
import { useApi } from '../../lib/useApi';

type Operation = keyof Prices;

const ROWS: { operation: Operation; label: string; hint: string }[] = [
    {
        operation: 'crawl_page',
        label: 'Crawling · credits per web page',
        hint: 'Each page a site crawl or a single URL indexes. Firecrawl bills us about a credit per page.',
    },
    {
        operation: 'embedding_chunk',
        label: 'Indexing · credits per chunk',
        hint: 'Each 2,000-character chunk embedded, for files, text, pages and Shopify. Unchanged content re-indexes free.',
    },
];

export function KnowledgePrices() {
    const api = useApi();
    const [prices, setPrices] = useState<Prices | null>(null);
    const [drafts, setDrafts] = useState<Record<Operation, string>>({ crawl_page: '', embedding_chunk: '' });
    const [error, setError] = useState<string | null>(null);
    const [saving, setSaving] = useState<Operation | null>(null);
    const [saved, setSaved] = useState<Operation | null>(null);

    const show = useCallback((next: Prices) => {
        setPrices(next);
        setDrafts({ crawl_page: String(next.crawl_page), embedding_chunk: String(next.embedding_chunk) });
    }, []);

    const load = useCallback(async () => {
        setError(null);
        try {
            show(await api.listCreditPrices());
        } catch (err) {
            setError(errorMessage(err));
        }
    }, [api, show]);

    useEffect(() => { void load(); }, [load]);

    const save = async (operation: Operation) => {
        setSaving(operation);
        setSaved(null);
        setError(null);
        try {
            show(await api.setCreditPrice(operation, Number(drafts[operation])));
            setSaved(operation);
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setSaving(null);
        }
    };

    if (!prices && !error) return <Loading pad="py-8" />;
    if (!prices) {
        return <ErrorState variant="block" icon={<AlertTriangle size={15} />} message={error ?? ''} onRetry={() => void load()} />;
    }

    return (
        <div className="space-y-4">
            {error && <ErrorState icon={<AlertTriangle size={15} />} message={error} />}
            <ul className="border border-ghost rounded-xl divide-y divide-ghost">
                {ROWS.map((row) => (
                    <PriceRow
                        key={row.operation}
                        {...row}
                        current={prices[row.operation]}
                        draft={drafts[row.operation]}
                        saving={saving === row.operation}
                        saved={saved === row.operation}
                        onDraft={(value) => setDrafts((d) => ({ ...d, [row.operation]: value }))}
                        onSave={() => void save(row.operation)}
                    />
                ))}
            </ul>
        </div>
    );
}

function PriceRow({ label, hint, current, draft, saving, saved, onDraft, onSave }: {
    label: string; hint: string; current: number; draft: string; saving: boolean; saved: boolean;
    onDraft: (value: string) => void; onSave: () => void;
}) {
    const valid = validPrice(draft);
    const changed = valid && Number(draft) !== current;
    return (
        <li className="flex flex-wrap items-end gap-3 px-4 py-3">
            <Input
                className="flex-1 min-w-[16rem]"
                label={label}
                hint={hint}
                type="number"
                step="0.01"
                min={0}
                max={1000}
                inputClassName="font-mono"
                value={draft}
                error={valid ? undefined : 'A number from 0 to 1000, at most four decimals.'}
                onChange={(e) => onDraft(e.target.value)}
            />
            <Button
                size="sm"
                onClick={onSave}
                loading={saving}
                disabled={!changed}
                icon={saved && !changed ? <Check size={13} /> : undefined}
            >
                {saved && !changed ? 'Saved' : 'Save'}
            </Button>
        </li>
    );
}
