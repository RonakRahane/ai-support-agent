'use client';

// Shopify has no policy webhook, so only the last import time is shown, never an up-to-date badge.

import { BookOpen, RefreshCw } from '../../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import type { Tone } from '@repo/ui/tone';
import type { ShopifyConnection, ShopifyStoreDocument } from '../../../../../lib/api';
import { knowledgeLine } from '../../../../../features/integrations/shopify';

function documentTone(status: string): Tone {
    if (status === 'READY') return 'success';
    if (status === 'FAILED') return 'danger';
    return 'info';
}

function documentLabel(status: string): string {
    if (status === 'READY') return 'Indexed';
    if (status === 'FAILED') return 'Failed';
    return 'Importing';
}

export function StoreKnowledge({
    connection,
    disabled,
    onRefresh,
}: {
    connection: ShopifyConnection;
    disabled: boolean;
    onRefresh: (connection: ShopifyConnection) => void;
}) {
    const { documents, indexed_at } = connection.knowledge;

    return (
        <div className="mt-3 rounded-lg border border-ghost p-3">
            <div className="flex items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2 min-w-0">
                    <BookOpen className="w-3.5 h-3.5 text-muted shrink-0" />
                    <span className="text-xs font-medium">Store knowledge</span>
                    <span className="text-[11px] text-muted truncate">
                        {knowledgeLine(indexed_at, documents.length)}
                    </span>
                </div>
                <Button
                    variant="ghost"
                    size="sm"
                    disabled={disabled}
                    onClick={() => onRefresh(connection)}
                    icon={<RefreshCw className="w-3.5 h-3.5" />}
                    title="Re-import this store's policies from Shopify"
                >
                    Refresh
                </Button>
            </div>

            {documents.length === 0 ? (
                <p className="text-[11px] text-muted">
                    {connection.agent_id
                        ? 'Nothing has been imported from this store yet. Policies are imported when a store is connected and again each day.'
                        : 'Assign this store to an agent to import its policies.'}
                </p>
            ) : (
                <ul className="space-y-1.5">
                    {documents.map((doc) => (
                        <DocumentRow key={doc.id} doc={doc} />
                    ))}
                </ul>
            )}
        </div>
    );
}

function DocumentRow({ doc }: { doc: ShopifyStoreDocument }) {
    return (
        <li className="text-[11px]">
            <div className="flex items-center gap-2 flex-wrap">
                <span className="font-medium">{doc.title}</span>
                <Badge tone={documentTone(doc.status)}>{documentLabel(doc.status)}</Badge>
                {doc.status === 'READY' && (
                    <span className="text-muted">
                        {doc.chunk_count} {doc.chunk_count === 1 ? 'passage' : 'passages'}
                    </span>
                )}
            </div>
            {doc.failure_reason && (
                <p className="text-warning mt-0.5">{doc.failure_reason}</p>
            )}
        </li>
    );
}
