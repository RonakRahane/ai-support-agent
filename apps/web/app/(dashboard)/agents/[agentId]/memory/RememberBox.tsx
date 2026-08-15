'use client';

// Waits while the editor holds unsaved text, so the two never race to write the notes.

import { useState, type FormEvent } from 'react';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Textarea } from '@repo/ui/field';
import { errorMessage } from '../../../../lib/api';
import { REMEMBER_MAX_CHARS } from '../../../../lib/api/notes';
import { rememberable } from '../../../../features/memory/notes';
import { ErrorNote } from './shared';

export function RememberBox({ disabled, onRemember }: { disabled: boolean; onRemember: (text: string) => Promise<void> }) {
    const [text, setText] = useState('');
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState<string | null>(null);
    const [added, setAdded] = useState<string | null>(null);

    const submit = async (event?: FormEvent) => {
        event?.preventDefault();
        if (!rememberable(text) || disabled) return;
        setBusy(true);
        setError(null);
        try {
            await onRemember(text.trim());
            setAdded(text.trim());
            setText('');
        } catch (err) { setError(errorMessage(err)); }
        finally { setBusy(false); }
    };

    return (
        <Card as="section" className="space-y-3" aria-labelledby="remember-this">
            <div>
                <h3 id="remember-this" className="text-[14px] font-medium text-foreground">Remember this</h3>
                <p className="mt-1 text-[13px] text-muted">A quick fact, added under Quick notes.</p>
            </div>
            <form onSubmit={submit} className="space-y-3">
                <Textarea
                    value={text}
                    onChange={(e) => { setText(e.target.value); setAdded(null); }}
                    onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void submit(); } }}
                    rows={3}
                    maxLength={REMEMBER_MAX_CHARS}
                    placeholder="We ship to Portugal and Spain only."
                    aria-label="A fact for the agent to remember"
                    disabled={disabled}
                />
                <Button type="submit" variant="primary" disabled={disabled || !rememberable(text)} loading={busy} className="w-full">
                    Remember
                </Button>
            </form>
            {disabled && <p className="text-[12px] text-muted">Save or discard your edits first.</p>}
            {added && !disabled && <p className="text-[12px] text-foreground" aria-live="polite">Added &ldquo;{added}&rdquo; to Quick notes.</p>}
            {error && <ErrorNote message={error} />}
            <p className="border-t border-ghost pt-3 text-[12px] text-muted">
                Only you and your team write notes. The agent reads them, and never adds to them.
            </p>
        </Card>
    );
}
