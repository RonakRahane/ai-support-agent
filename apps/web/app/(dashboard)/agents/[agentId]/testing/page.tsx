'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Plus, Settings2 } from '../../../../components/glyphs';
import { useActiveAgentId } from '../../../../components/layout/AgentContext';
import { agentPath } from '../../../../components/layout/agentRoute';
import { PageHeader } from '../../../../components/layout/PageHeader';
import { useConfirmDelete } from '../../../../components/deletes/ConfirmDelete';
import { useCanDelete } from '../../../../features/deletes/useCanDelete';
import { distinctQuestions } from '../../../../features/testing/conversation';
import { useChatTesting } from '../../../../features/testing/useChatTesting';
import { ChatHistory } from './ChatHistory';
import { Composer } from './Composer';
import { DeleteTestChats } from './DeleteTestChats';
import { MessageList } from './MessageList';
import { useApi } from '../../../../lib/useApi';

export default function ChatTestingPage() {
    const activeAgentId = useActiveAgentId();
    const api = useApi();
    const [input, setInput] = useState('');
    const [suggestions, setSuggestions] = useState<string[]>([]);

    useEffect(() => {
        if (!activeAgentId) return;
        let cancelled = false;
        // 12 rows leave up to four distinct chips once repeats and very short ones are dropped.
        api.listConversations(activeAgentId, 'customer', 12)
            .then((rows) => {
                if (cancelled) return;
                setSuggestions(distinctQuestions(rows.map((row) => row.preview)));
            })
            .catch(() => { /* no chips is a fine state, so a failure here is silent */});
        return () => { cancelled = true; };
    }, [api, activeAgentId]);
    const {
        activeAgent, messages, history, historyLoading, messagesLoading,
        loading, conversationId, streamStatus, selectConversation, send, stop, retry, reset,
        leaveConversation, forget, historyError, transcriptError, reloadHistory, retryTranscript,
    } = useChatTesting();
    const canDelete = useCanDelete();
    const deletes = useConfirmDelete('chat', api.deleteConversation, { onDeleted: leaveConversation, onRemoved: forget });

    const handleSend = (text: string) => {
        if (send(text)) setInput('');
    };
    const startNew = () => { reset(); setInput(''); };

    return (
        <div className="mx-auto max-w-[1400px] space-y-4 sm:space-y-6 px-4 pb-12 pt-6 md:px-8 lg:flex lg:h-[calc(var(--card-inner)*1.5)] lg:flex-col lg:pb-6">
            <PageHeader
                title="Testing"
                description="Ask what a customer would and see how the agent decided. Answers use credits, but nothing here reaches a customer or counts on the Dashboard."
            >
                <div className="flex flex-wrap items-center justify-end gap-2 max-sm:w-full">
                    {canDelete && activeAgentId && (
                        <DeleteTestChats
                            agentId={activeAgentId}
                            disabled={historyLoading || history.length === 0}
                            onDeleted={() => { stop(); startNew(); reloadHistory(); }}
                        />
                    )}
                    <Button variant="secondary" icon={<Plus size={14} />} onClick={startNew}>
                        New conversation
                    </Button>
                </div>
            </PageHeader>

            <div className="grid grid-cols-1 gap-5 lg:min-h-0 lg:flex-1 lg:grid-cols-[300px_minmax(0,1fr)]">
                <ChatHistory
                    history={history}
                    loading={historyLoading}
                    error={historyError}
                    onRetry={reloadHistory}
                    conversationId={conversationId}
                    onSelect={selectConversation}
                    leaving={deletes.leaving}
                    onDelete={canDelete ? deletes.ask : null}
                />

                {/* min-w-0 lets this grid child shrink, so a long unbroken token cannot overflow. */}
                <Card padding="none" className="flex h-[calc(100dvh-5.5rem)] min-h-[440px] min-w-0 flex-col overflow-hidden sm:h-auto sm:min-h-[720px] lg:min-h-0">
                    <div className="flex h-12 shrink-0 items-center justify-between border-b px-4">
                        <div className="min-w-0">
                            <p className="truncate text-[13px] font-medium text-foreground">
                                {activeAgent ? activeAgent.name : 'Agent'}
                            </p>
                        </div>
                        <p className="hidden text-[12px] text-muted sm:block">
                            {conversationId ? 'Saved test conversation' : 'New test conversation'}
                        </p>
                        <Link
                            href={agentPath(activeAgentId ?? '', 'settings')}
                            aria-label="Open this agent's settings"
                            title="Agent settings"
                            className="ml-3 inline-flex h-8 w-8 items-center justify-center rounded-lg text-muted transition-colors hover:bg-surface-hover hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/60"
                        >
                            <Settings2 size={16} />
                        </Link>
                    </div>

                    <MessageList
                        messages={messages}
                        loading={messagesLoading}
                        agentName={activeAgent ? activeAgent.name : null}
                        streamStatus={streamStatus}
                        transcriptError={transcriptError}
                        onRetryTranscript={retryTranscript}
                        onRetry={retry}
                        busy={loading}
                    />

                    <Composer
                        value={input}
                        onChange={setInput}
                        onSend={handleSend}
                        onStop={stop}
                        busy={loading}
                        disabled={loading}
                        showSuggestions={messages.length === 0}
                        suggestions={suggestions}
                        placeholder={activeAgent ? `Ask ${activeAgent.name} a question…` : 'Ask a question…'}
                    />
                </Card>
            </div>

            {deletes.dialog}
        </div>
    );
}
