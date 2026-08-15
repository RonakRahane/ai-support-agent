'use client';

// Nothing is chosen automatically, since either choice would silently drop someone's writing.

import { AlertTriangle } from '../../../../components/glyphs';
import { Button } from '@repo/ui/button';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import type { AgentNotes } from '../../../../lib/api';
import { editedLine } from '../../../../features/memory/notes';

export function ConflictNotice({ saved, busy, onKeepMine, onUseSaved }: {
    saved: AgentNotes;
    busy: boolean;
    onKeepMine: () => void;
    onUseSaved: () => void;
}) {
    return (
        <div role="alert" className="space-y-3 border-b border-warning/20 bg-warning/5 px-4 py-3 sm:px-5">
            <div className="flex gap-2.5">
                <AlertTriangle size={15} className="mt-0.5 shrink-0 text-warning" />
                <div className="min-w-0">
                    <p className="text-[13px] font-medium text-foreground">These notes changed while you were editing.</p>
                    <p className="mt-1 text-[13px] text-muted">
                        Your text is still below. {editedLine(saved) ?? 'Someone saved a newer version.'}
                    </p>
                </div>
            </div>
            <details className="text-[12px] text-muted">
                <summary className="cursor-pointer select-none">Show the saved version</summary>
                <div className="mt-2 max-h-64 overflow-y-auto rounded-lg border border-ghost bg-base p-3">
                    {saved.content_md.trim()
                        ? <FormattedMessage content={saved.content_md} size="sm" />
                        : <p className="text-[13px]">The saved notes are empty.</p>}
                </div>
            </details>
            <div className="flex flex-wrap gap-2">
                <Button variant="primary" size="sm" onClick={onKeepMine} loading={busy}>Save mine instead</Button>
                <Button variant="ghost" size="sm" onClick={onUseSaved} disabled={busy} className="border border-ghost">Use the saved version</Button>
            </div>
        </div>
    );
}
