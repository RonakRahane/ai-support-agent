'use client';

import { useState, type ReactNode } from 'react';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Textarea } from '@repo/ui/field';
import { Send } from '../../../../components/glyphs';
import type { InboxTicketDetail } from '../../../../lib/api';
import { canReply, replyWillClaim } from '../../../../features/inbox/state';
import { replyToAddress } from '../../../../features/inbox/replyTo';

const MAX_REPLY_CHARS = 5000;

function ReplyToNote({ address }: { address: string }) {
    return (
        <p className="text-[12px] leading-relaxed text-muted">
            The customer left{' '}
            <a href={`mailto:${address}`} className="font-medium text-foreground underline underline-offset-2">{address}</a>
            {' '}and was told the team would reply there. A reply sent here waits in their chat until they reopen it.
        </p>
    );
}

export interface ReplyComposerProps {
    agentName: string;
    busy: boolean;
    notice: string | null;
    error?: string | null;
    hint?: string;
    topNote?: ReactNode;
    onSend: (body: string) => Promise<boolean>;
}

export function ReplyComposer({
    agentName,
    busy,
    notice,
    error,
    hint = 'Sent as a reply from a person, not from the agent.',
    topNote,
    onSend,
}: ReplyComposerProps) {
    const [text, setText] = useState('');
    const trimmed = text.trim();
    const tooLong = trimmed.length > MAX_REPLY_CHARS;

    const send = async () => {
        if (!trimmed || tooLong) return;
        if (await onSend(trimmed)) setText('');
    };

    return (
        <Card padding="sm" className="space-y-2">
            {topNote}
            <Textarea
                label={`Reply to the customer as ${agentName}`}
                value={text}
                rows={3}
                onChange={(event) => setText(event.target.value)}
                placeholder="This goes straight into the customer's conversation."
                error={tooLong
                    ? `${trimmed.length} characters. The limit is ${MAX_REPLY_CHARS}.`
                    : (error ?? undefined)}
            />
            <div className="flex flex-wrap items-center gap-2">
                <Button
                    variant="primary"
                    icon={<Send className="h-3.5 w-3.5" />}
                    loading={busy}
                    disabled={!trimmed || tooLong}
                    onClick={send}
                >
                    Send reply
                </Button>
            </div>
            <p className="text-[11px] leading-relaxed text-muted">{hint}</p>
            {notice && <p className="text-[11px] text-success">{notice}</p>}
        </Card>
    );
}

export function ReplyBox({ detail, agentName, busy, notice, onSend }: {
    detail: InboxTicketDetail;
    agentName: string;
    busy: boolean;
    notice: string | null;
    onSend: (body: string) => Promise<boolean>;
}) {
    const allowed = canReply(detail.state);
    const claims = replyWillClaim(detail.state, detail.assigned_to);
    const replyTo = replyToAddress(detail.context);

    if (!allowed) {
        return (
            <Card padding="sm">
                <p className="text-xs text-muted">
                    This thread is closed. Reopen it to reply.
                </p>
            </Card>
        );
    }

    return (
        <ReplyComposer
            agentName={agentName}
            busy={busy}
            notice={notice}
            onSend={onSend}
            topNote={replyTo ? <ReplyToNote address={replyTo} /> : undefined}
            hint={
                claims
                    ? 'Sent as a reply from a person, not from the agent. Sending also claims this ticket and starts work on it.'
                    : 'Sent as a reply from a person, not from the agent.'
            }
        />
    );
}
