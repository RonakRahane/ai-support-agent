'use client';

import { useState } from 'react';
import { Check, Copy, KeyRound } from '../../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Input } from '@repo/ui/field';
import { ErrorState } from '@repo/ui/error-state';
import { Skeleton } from '@repo/ui/skeleton';

import type { WidgetKeyState } from '../../../../../lib/api';

const CONFIRM_PHRASE = 'rotate';

export function WidgetKey({
    state, error, busy, onReload, onRotate,
}: {
    state: WidgetKeyState | null;
    error: string | null;
    busy: boolean;
    onReload: () => void;
    onRotate: () => Promise<boolean>;
}) {
    const [confirming, setConfirming] = useState(false);
    const [typed, setTyped] = useState('');

    const rotate = async () => {
        if (await onRotate()) {
            setConfirming(false);
            setTyped('');
        }
    };

    if (error) {
        return <ErrorState title="Could not read this agent's widget key" message={error} onRetry={onReload} />;
    }
    if (!state) return <Skeleton className="h-40 w-full" />;

    return (
        <Card padding="md">
            <div className="flex items-center gap-2">
                <KeyRound size={14} className="text-muted" />
                <h2 className="text-[13px] font-semibold text-foreground">Widget key</h2>
                {state.legacy_agent_id_accepted && <Badge tone="neutral">Never rotated</Badge>}
            </div>

            <p className="text-[12px] text-muted mt-1 leading-relaxed">
                The public key in your install snippet. Rotate it to stop old copies
                of the snippet from working.
            </p>

            <KeyLine value={state.public_key} />

            <p className="text-[11px] text-muted mt-2">
                {state.rotated_at
                    ? `Last rotated ${new Date(state.rotated_at).toLocaleString()}.`
                    : 'This agent is still on its first key, so older snippets that use '
                      + 'the agent id also work. Rotating stops them.'}
            </p>

            {confirming ? (
                <RotateConfirm
                    typed={typed}
                    onType={setTyped}
                    busy={busy}
                    onCancel={() => { setConfirming(false); setTyped(''); }}
                    onConfirm={rotate}
                />
            ) : (
                <Button className="mt-4" size="sm" variant="danger" onClick={() => setConfirming(true)}>
                    Rotate key
                </Button>
            )}
        </Card>
    );
}

function RotateConfirm({
    typed, onType, busy, onCancel, onConfirm,
}: {
    typed: string;
    onType: (value: string) => void;
    busy: boolean;
    onCancel: () => void;
    onConfirm: () => void;
}) {
    return (
        <div className="mt-4 rounded-lg border border-danger/20 bg-danger/5 p-3">
            <p className="text-[12px] text-foreground leading-relaxed">
                Your widget stops answering on your site, including for visitors
                mid-chat, until you paste the new snippet. Old copies of the snippet
                stop working for good.
            </p>
            <Input
                className="mt-3"
                value={typed}
                onChange={(e) => onType(e.target.value)}
                placeholder={`Type ${CONFIRM_PHRASE} to confirm`}
                aria-label={`Type ${CONFIRM_PHRASE} to confirm rotating the widget key`}
            />
            <div className="mt-3 flex items-center gap-2">
                <Button
                    size="sm"
                    variant="danger"
                    loading={busy}
                    disabled={typed.trim().toLowerCase() !== CONFIRM_PHRASE}
                    onClick={onConfirm}
                >
                    Rotate now
                </Button>
                <Button size="sm" variant="ghost" onClick={onCancel} disabled={busy}>
                    Cancel
                </Button>
            </div>
        </div>
    );
}

// Shown unmasked: the key is public in the page source of every site that runs the widget.
function KeyLine({ value }: { value: string | null }) {
    const [copied, setCopied] = useState(false);

    return (
        <div className="mt-3 flex items-center gap-2">
            <code className="flex-1 truncate rounded-lg border border-ghost bg-base px-3 py-2 font-mono text-[12px] text-foreground">
                {value ?? '—'}
            </code>
            <Button
                variant="ghost"
                size="sm"
                disabled={!value}
                aria-label="Copy widget key"
                onClick={() => {
                    if (!value) return;
                    navigator.clipboard?.writeText(value);
                    setCopied(true);
                    window.setTimeout(() => setCopied(false), 1500);
                }}
            >
                {copied ? <Check size={13} /> : <Copy size={13} />}
            </Button>
        </div>
    );
}
