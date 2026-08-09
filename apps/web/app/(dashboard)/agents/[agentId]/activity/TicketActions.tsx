'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Textarea } from '@repo/ui/field';
import { CheckCircle2, RotateCcw, UserCheck } from '../../../../components/glyphs';
import type { InboxState, InboxTicketDetail } from '../../../../lib/api';
import { canReopen, canResolve, moveOptions } from '../../../../features/inbox/state';

export function TicketActions({ detail, busy, onClaim, onMove, onResolve, onReopen }: {
    detail: InboxTicketDetail;
    busy: boolean;
    onClaim: () => void;
    onMove: (to: InboxState) => void;
    onResolve: (notes: string) => Promise<boolean>;
    onReopen: (reason: string) => Promise<boolean>;
}) {
    const [text, setText] = useState('');
    const moves = moveOptions(detail.state);
    const settled = canReopen(detail.state);

    const submit = async () => {
        if (settled ? await onReopen(text) : await onResolve(text)) setText('');
    };

    return (
        <Card padding="sm" className="space-y-2">
            <Textarea
                value={text}
                rows={2}
                onChange={(event) => setText(event.target.value)}
                aria-label={settled ? 'Why is this being reopened?' : 'Resolution notes'}
                placeholder={settled
                    ? 'Why is this being reopened? (optional)'
                    : 'Note for your team (optional). The agent may learn how to handle cases like this from it.'}
            />
            <div className="flex flex-wrap items-center gap-2">
                {settled && (
                    <Button
                        variant="primary"
                        loading={busy}
                        icon={<RotateCcw className="h-3.5 w-3.5" />}
                        onClick={() => void submit()}
                    >
                        Reopen
                    </Button>
                )}
                {!settled && canResolve(detail.state) && (
                    <Button
                        variant="primary"
                        loading={busy}
                        icon={<CheckCircle2 className="h-3.5 w-3.5" />}
                        onClick={() => void submit()}
                    >
                        Resolve
                    </Button>
                )}
                {moves.map((move) => (
                    <Button
                        key={move.to}
                        disabled={busy}
                        title={move.hint}
                        icon={move.to === 'ASSIGNED' && detail.state === 'ESCALATED'
                            ? <UserCheck className="h-3.5 w-3.5" />
                            : undefined}
                        onClick={() => (move.to === 'ASSIGNED' && detail.state === 'ESCALATED'
                            ? onClaim()
                            : onMove(move.to))}
                    >
                        {move.label}
                    </Button>
                ))}
                {moves.length === 0 && !settled && !canResolve(detail.state) && (
                    <p className="text-[11px] text-muted">
                        Closed is terminal. Nothing moves out of it.
                    </p>
                )}
            </div>
            {detail.state === 'ESCALATED' && (
                <p className="text-[11px] leading-relaxed text-muted">{moves[0]?.hint}</p>
            )}
        </Card>
    );
}
