'use client';

import { useCallback, useEffect, useMemo, useState } from 'react';
import { MessageSquare, Search } from '../../../../components/glyphs';
import { Card } from '@repo/ui/card';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { Loading } from '@repo/ui/spinner';

import { errorMessage, type ConversationRow } from '../../../../lib/api';
import { timeAgo } from '../../../../features/testing/conversation';
import { DELETE_COPY, exitClass, exitInner } from '../../../../features/deletes/rows';
import { useCanDelete } from '../../../../features/deletes/useCanDelete';
import { useConfirmDelete } from '../../../../components/deletes/ConfirmDelete';
import { RowDeleteButton } from '../../../../components/deletes/RowDeleteButton';
import { ReplyComposer } from './ReplyBox';
import { Transcript } from './Transcript';
import { useApi } from '../../../../lib/useApi';
import { BackToList, useMobileDetail } from '../../../../components/layout/MobileDetail';
import { useLiveRefresh } from '../../../../lib/useLiveRefresh';

function revisionOf(row: ConversationRow | undefined): string | undefined {
    return row ? `${row.message_count}:${row.last_activity ?? ''}` : undefined;
}

export function ChatLogs({ agentId, agentName = 'Support' }: { agentId: string; agentName?: string }) {
    const api = useApi();

    const [rows, setRows] = useState<ConversationRow[] | null>(null);
    const [error, setError] = useState<string | null>(null);
    const [openId, setOpenId] = useState<string | null>(null);
    const [query, setQuery] = useState('');
    const [replyBusy, setReplyBusy] = useState(false);
    const [replyNotice, setReplyNotice] = useState<string | null>(null);
    const [replyError, setReplyError] = useState<string | null>(null);
    const pane = useMobileDetail();

    const load = useCallback(async (background = false) => {
        if (!background) setError(null);
        try {
            setRows(await api.listConversations(agentId, 'customer', 50, { fresh: background }));
            setError(null);
        } catch (err) {
            if (background) return;
            setRows(null);
            setError(errorMessage(err));
        }
    }, [api, agentId]);

    useEffect(() => { void load(); }, [load]);
    useLiveRefresh(() => { void load(true); }, { poll: true });
    useEffect(() => {
        setReplyNotice(null);
        setReplyError(null);
    }, [openId]);

    const visibleRows = useMemo(() => {
        if (!rows) return [];
        const needle = query.trim().toLowerCase();
        if (!needle) return rows;
        return rows.filter((row) =>
            (row.preview ?? '').toLowerCase().includes(needle)
            || row.status.toLowerCase().includes(needle),
        );
    }, [rows, query]);

    const sendReply = async (body: string): Promise<boolean> => {
        if (!openId) return false;
        setReplyBusy(true);
        setReplyNotice(null);
        setReplyError(null);
        try {
            const receipt = await api.replyToConversation(openId, agentId, body);
            setReplyNotice(
                receipt.delivery === 'live'
                    ? 'Sent live to the customer’s open chat.'
                    : 'Saved — waits in their chat until they reopen it.',
            );
            await load(true);
            return true;
        } catch (err) {
            setReplyError(errorMessage(err));
            return false;
        } finally {
            setReplyBusy(false);
        }
    };

    const canDelete = useCanDelete();
    const deletes = useConfirmDelete('chat', api.deleteConversation, {
        handOver: { selected: openId, ids: (rows ?? []).map((row) => row.id), select: setOpenId },
        onRemoved: (id) => setRows((current) => current && current.filter((row) => row.id !== id)),
    });

    if (error) {
        return (
            <ErrorState
                message={`Chat logs could not be loaded: ${error}.`}
                detail="Nothing is listed rather than an empty list, which would read as no customers."
                onRetry={() => void load()}
            />
        );
    }

    if (rows === null) return <Loading label="Loading chat logs" />;

    if (rows.length === 0) {
        return (
            <EmptyState
                icon={<MessageSquare size={16} />}
                title="No customer conversations yet"
                description="Conversations from the widget on your site appear here, whether the agent answered them or handed them to you. Your own testing is on the Testing tab."
            />
        );
    }

    return (
        <div className="grid grid-cols-1 gap-5 lg:min-h-0 lg:flex-1 lg:grid-cols-[340px_minmax(0,1fr)]">
            <Card padding="none" className={`overflow-hidden lg:flex lg:min-h-0 lg:flex-col ${pane.listClass}`}>
                <div className="flex items-center justify-between border-b px-4 py-3">
                    <p className="text-[13px] font-medium text-foreground">Conversations</p>
                    <p className="text-[12px] tabular-nums text-muted">
                        {query.trim() ? `${visibleRows.length} / ${rows.length}` : rows.length}
                    </p>
                </div>
                <div className="border-b px-3 py-2">
                    <label className="flex items-center gap-2 rounded-lg border border-ghost bg-base px-2.5 py-1.5 focus-within:border-subtle">
                        <Search size={14} className="shrink-0 text-muted" />
                        <input
                            type="search"
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            placeholder="Search conversations…"
                            aria-label="Search conversations"
                            className="w-full border-none bg-transparent text-[12.5px] text-foreground outline-none placeholder:text-muted"
                        />
                    </label>
                </div>
                {visibleRows.length === 0 ? (
                    <p className="p-4 text-[12.5px] text-muted">No matching conversations.</p>
                ) : (
                <ul className="divide-y lg:min-h-0 lg:flex-1 lg:overflow-y-auto hide-scrollbar" aria-label="Conversations">
                    {visibleRows.map((row) => {
                        const active = openId === row.id;
                        const folding = deletes.leaving.has(row.id);
                        return (
                            <li key={row.id} className={exitClass(folding)}>
                                <div className={`group relative ${exitInner(folding)}`}>
                                    <button
                                        type="button"
                                        onClick={() => { setOpenId(row.id); pane.show(); }}
                                        aria-current={active ? 'true' : undefined}
                                        className={`relative w-full py-3 pl-4 pr-12 text-left transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-accent/60 ${
                                            active ? 'bg-surface-hover' : 'hover:bg-surface-hover/60'
                                        }`}
                                    >
                                        <span className="block truncate text-[13px] text-foreground">
                                            {row.preview || 'No opening message recorded'}
                                        </span>
                                        <span className="mt-1 block text-[12px] text-muted">
                                            {row.message_count} {row.message_count === 1 ? 'message' : 'messages'}
                                            {' · '}{row.status}
                                            {row.last_activity ? ` · ${timeAgo(row.last_activity)}` : ''}
                                        </span>
                                    </button>
                                    {canDelete && (
                                        <RowDeleteButton
                                            label={DELETE_COPY.chat.label}
                                            onClick={() => deletes.ask(row.id)}
                                            className="absolute right-2.5 top-1/2 -translate-y-1/2"
                                        />
                                    )}
                                </div>
                            </li>
                        );
                    })}
                </ul>
                )}
            </Card>
            <Card padding="none" className={`overflow-hidden lg:flex lg:min-h-0 lg:flex-col ${pane.detailClass}`}>
                <BackToList label="All conversations" onBack={pane.back} anchor={pane.anchor} />
                {openId
                    ? (
                        <div className="flex min-h-0 flex-1 flex-col">
                            <Transcript conversationId={openId} revision={revisionOf(rows.find((row) => row.id === openId))} />
                            <div className="border-t border-ghost p-4">
                                <ReplyComposer
                                    agentName={agentName}
                                    busy={replyBusy}
                                    notice={replyNotice}
                                    error={replyError}
                                    hint="Delivered live if the visitor still has the chat open; otherwise waits until they return."
                                    onSend={sendReply}
                                />
                            </div>
                        </div>
                    )
                    : (
                        <EmptyState
                            flush
                            icon={<MessageSquare size={24} />}
                            title="Pick a conversation"
                            description="The customer's messages and the agent's answers open here."
                            className="flex h-full flex-col justify-center"
                        />
                    )}
            </Card>
            {deletes.dialog}
        </div>
    );
}
