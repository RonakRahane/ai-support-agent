'use client';

import { useState, type KeyboardEvent } from 'react';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Chip } from '@repo/ui/chip';
import { Meter } from '@repo/ui/meter';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import type { AgentNotes } from '../../../../lib/api';
import { NOTES_HARD_LIMIT } from '../../../../lib/api/notes';
import {
    charCount, countLabel, editedLine, noteMeter, overLimit, statusLine,
} from '../../../../features/memory/notes';
import { ConflictNotice } from './ConflictNotice';
import { ErrorNote } from './shared';

const PLACEHOLDER = `## October offer
20% off everything with code OCT20 until 31 October.

## Opening hours
Monday to Friday, 9:00–17:00. Closed on public holidays.`;

export interface NotesEditorProps {
    notes: AgentNotes;
    draft: string;
    onDraft: (text: string) => void;
    dirty: boolean;
    saving: boolean;
    error: string | null;
    conflict: AgentNotes | null;
    onSave: () => void;
    onDiscard: () => void;
    onKeepMine: () => void;
    onUseSaved: () => void;
}

export function NotesEditor(props: NotesEditorProps) {
    const { notes, draft, onDraft, conflict } = props;
    const [mode, setMode] = useState<'write' | 'preview'>('write');
    const chars = charCount(draft);
    const blocked = overLimit(chars, notes.chars, notes.max_chars) || chars > NOTES_HARD_LIMIT;
    const canSave = props.dirty && !props.saving && !conflict && !blocked;

    const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
        if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') {
            event.preventDefault();
            if (canSave) props.onSave();
        }
    };

    return (
        <Card padding="none" className="overflow-hidden transition-colors duration-150 focus-within:border-subtle">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ghost px-4 py-3 sm:px-5">
                <h3 className="text-[14px] font-medium text-foreground">Notes</h3>
                <div role="group" className="flex items-center gap-1" aria-label="Editor view">
                    <Chip active={mode === 'write'} onClick={() => setMode('write')}>Write</Chip>
                    <Chip active={mode === 'preview'} onClick={() => setMode('preview')}>Preview</Chip>
                </div>
            </div>
            {conflict && <ConflictNotice saved={conflict} busy={props.saving} onKeepMine={props.onKeepMine} onUseSaved={props.onUseSaved} />}
            {mode === 'write' ? (
                <textarea
                    value={draft}
                    onChange={(e) => onDraft(e.target.value)}
                    onKeyDown={onKeyDown}
                    placeholder={PLACEHOLDER}
                    spellCheck
                    aria-label="Notes, in markdown"
                    className="block min-h-[22rem] w-full resize-y bg-card px-4 py-4 font-mono text-[13px] text-foreground outline-none placeholder:text-subtle sm:px-5 lg:min-h-[28rem]"
                />
            ) : (
                <div className="min-h-[22rem] px-4 py-4 sm:px-5 lg:min-h-[28rem]">
                    {draft.trim() ? <FormattedMessage content={draft} size="sm" /> : <p className="text-[13px] text-muted">Nothing to preview yet.</p>}
                </div>
            )}
            <EditorFooter {...props} chars={chars} canSave={canSave} blocked={blocked} />
        </Card>
    );
}

function EditorFooter({ notes, dirty, saving, error, onSave, onDiscard, chars, canSave, blocked }: NotesEditorProps & {
    chars: number; canSave: boolean; blocked: boolean;
}) {
    const meter = noteMeter(chars, notes.max_chars);
    const edited = editedLine(notes);
    const attention = dirty || !notes.indexed;

    return (
        <div className="space-y-3 border-t border-ghost px-4 py-3 sm:px-5">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px]">
                <p className="flex items-center gap-2 text-foreground" aria-live="polite">
                    <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${attention ? 'bg-warning' : 'bg-foreground/40'}`} />
                    {statusLine(notes, { dirty, saving })}
                </p>
                {edited && <p className="text-muted">{edited}</p>}
            </div>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
                <div className="min-w-[180px] flex-1 space-y-1.5">
                    {meter && <Meter percent={meter.percent} tone={meter.tone} height={4} label="Notes length against your plan" />}
                    <p className={`text-[11px] tabular-nums ${meter?.over ? 'text-danger' : 'text-muted'}`}>{countLabel(chars, notes.max_chars)}</p>
                </div>
                <div className="flex items-center gap-2">
                    {dirty && <Button variant="ghost" onClick={onDiscard} disabled={saving} className="border border-ghost">Discard changes</Button>}
                    <Button variant="primary" onClick={onSave} disabled={!canSave} loading={saving} title="Save (⌘S)">
                        {saving ? 'Saving…' : 'Save notes'}
                    </Button>
                </div>
            </div>
            {blocked && dirty && (
                <p className="text-[12px] text-danger">
                    {chars > NOTES_HARD_LIMIT
                        ? `Notes can be at most ${NOTES_HARD_LIMIT.toLocaleString('en-US')} characters.`
                        : 'Longer than your plan allows. Shorten your notes, or upgrade to keep more.'}
                </p>
            )}
            {error && <ErrorNote message={error} />}
        </div>
    );
}
