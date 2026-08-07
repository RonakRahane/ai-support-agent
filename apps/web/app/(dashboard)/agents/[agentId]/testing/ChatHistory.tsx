'use client';

import { AlertTriangle } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Loading } from '@repo/ui/spinner';
import { RowDeleteButton } from '../../../../components/deletes/RowDeleteButton';
import { DELETE_COPY, exitClass, exitInner } from '../../../../features/deletes/rows';
import { timeAgo, type HistoryItem } from '../../../../features/testing/conversation';

export function ChatHistory({
    history,
    loading,
    error,
    onRetry,
    conversationId,
    onSelect,
    leaving,
    onDelete,
}: {
    history: HistoryItem[];
    loading: boolean;
    error: string | null;
    onRetry: () => void;
    conversationId: string | null;
    onSelect: (id: string) => void;
    leaving: ReadonlySet<string>;
    onDelete: ((id: string) => void) | null;
}) {
    return (
        <Card padding="none" className="flex flex-col overflow-hidden max-lg:order-last max-lg:max-h-80 lg:min-h-0">
            <div className="flex h-12 shrink-0 items-center justify-between border-b px-4">
                <p className="text-[13px] font-medium text-foreground">History</p>
                {!loading && !error && (
                    <p className="text-[12px] tabular-nums text-muted">{history.length}</p>
                )}
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto hide-scrollbar">
                {loading ? (
                    <Loading label="Loading history…" size={14} pad="p-6" className="text-xs" />
                ) : error ? (
                    <div className="space-y-3 px-4 py-5">
                        <p className="flex items-start gap-2 text-[12px] text-danger">
                            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                            <span>Past conversations could not be loaded. {error}</span>
                        </p>
                        <Button size="sm" onClick={onRetry}>Try again</Button>
                    </div>
                ) : history.length === 0 ? (
                    <p className="px-4 py-8 text-center text-[13px] text-muted">
                        No test conversations yet. Ask something to start one.
                    </p>
                ) : (
                    <ul className="divide-y" aria-label="Past test conversations">
                        {history.map((item) => {
                            const active = conversationId === item.id;
                            const folding = leaving.has(item.id);
                            return (
                                <li key={item.id} className={exitClass(folding)}>
                                    <div className={`group relative ${exitInner(folding)}`}>
                                        <button
                                            type="button"
                                            onClick={() => onSelect(item.id)}
                                            aria-current={active ? 'true' : undefined}
                                            className={`relative w-full py-3 pl-4 pr-12 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60 ${
                                                active ? 'bg-surface-hover' : 'hover:bg-surface-hover/60'
                                            }`}
                                        >
                                            <span className="block truncate text-[13px] text-foreground">{item.preview || 'Conversation'}</span>
                                            <span className="mt-1 block text-[12px] text-muted">
                                                {timeAgo(item.last_activity || item.created_at)}
                                            </span>
                                        </button>
                                        {onDelete && (
                                            <RowDeleteButton
                                                label={DELETE_COPY.chat.label}
                                                onClick={() => onDelete(item.id)}
                                                className="absolute right-2.5 top-1/2 -translate-y-1/2"
                                            />
                                        )}
                                    </div>
                                </li>
                            );
                        })}
                    </ul>
                )}
            </div>
        </Card>
    );
}
