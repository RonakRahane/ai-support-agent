'use client';

import { Fragment, useState, type ReactNode } from 'react';
import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { Textarea } from '@repo/ui/field';

import {
    APPLY_UNPROVEN_TITLE, ROLLBACK_REASON_MAX, ROLLBACK_TITLE, applyUnprovenNote, rollbackNote,
} from '../../../../features/improvement/impact';
import { DISMISS_TITLE, dismissNote, type CardAction } from '../../../../features/improvement/suggestions';
import type { CardWrite } from '../../../../features/improvement/useSuggestions';
import type { SuggestionKind } from '../../../../lib/api';

export interface ActionHandlers {
    edit: () => void;
    apply: () => void;
    dismiss: () => void;
    rollBack: (reason: string) => void;
}

export function ActionRow({ kind, actions, pending, emphasiseRollback, test, learn, on }: {
    kind: SuggestionKind;
    actions: CardAction[];
    pending: CardWrite | null;
    emphasiseRollback: boolean;
    test?: ReactNode;
    learn?: ReactNode;
    on: ActionHandlers;
}) {
    const idle = pending === null;
    const button = (action: CardAction) => {
        switch (action) {
            case 'test':
                return test ?? null;
            case 'learn':
                return learn ?? null;
            case 'apply':
                return <Button size="sm" variant="primary" loading={pending === 'apply'} disabled={!idle} onClick={on.apply}>Apply</Button>;
            case 'apply_unproven':
                return <ApplyUnprovenButton kind={kind} pending={pending === 'apply'} disabled={!idle} onConfirm={on.apply} />;
            case 'edit':
                return <Button size="sm" disabled={!idle} onClick={on.edit}>Edit</Button>;
            case 'dismiss':
                return <DismissButton kind={kind} pending={pending === 'dismiss'} disabled={!idle} onConfirm={on.dismiss} />;
            case 'rollback':
                return (
                    <RollBackButton
                        kind={kind} emphasise={emphasiseRollback} pending={pending === 'rollback'} disabled={!idle}
                        onConfirm={on.rollBack}
                    />
                );
        }
    };
    return <>{actions.map((action) => <Fragment key={action}>{button(action)}</Fragment>)}</>;
}

function Confirm({ open, title, note, keep, act, onClose, onAct, children }: {
    open: boolean; title: string; note: string; keep: string; act: string;
    onClose: () => void; onAct: () => void; children?: ReactNode;
}) {
    return (
        <Dialog open={open} onClose={onClose} title={title}>
            <p>{note}</p>
            {children}
            <DialogActions>
                <Button variant="ghost" className="border border-ghost" onClick={onClose}>{keep}</Button>
                <Button variant="primary" onClick={onAct}>{act}</Button>
            </DialogActions>
        </Dialog>
    );
}

function ApplyUnprovenButton({ kind, pending, disabled, onConfirm }: {
    kind: SuggestionKind; pending: boolean; disabled: boolean; onConfirm: () => void;
}) {
    const [confirming, setConfirming] = useState(false);
    return (
        <>
            <Button size="sm" loading={pending} disabled={disabled} onClick={() => setConfirming(true)}>
                Apply without a passing test
            </Button>
            <Confirm
                open={confirming} title={APPLY_UNPROVEN_TITLE} note={applyUnprovenNote(kind)} keep="Not now" act="Apply"
                onClose={() => setConfirming(false)} onAct={() => { setConfirming(false); onConfirm(); }}
            />
        </>
    );
}

export function DismissButton({ kind, pending, disabled, onConfirm }: {
    kind: SuggestionKind; pending: boolean; disabled: boolean; onConfirm: () => void;
}) {
    const [confirming, setConfirming] = useState(false);
    return (
        <>
            <Button size="sm" variant="ghost" loading={pending} disabled={disabled} onClick={() => setConfirming(true)}>
                Dismiss
            </Button>
            <Confirm
                open={confirming} title={DISMISS_TITLE} note={dismissNote(kind)} keep="Keep it" act="Dismiss"
                onClose={() => setConfirming(false)} onAct={() => { setConfirming(false); onConfirm(); }}
            />
        </>
    );
}

function RollBackButton({ kind, emphasise, pending, disabled, onConfirm }: {
    kind: SuggestionKind; emphasise: boolean; pending: boolean; disabled: boolean; onConfirm: (reason: string) => void;
}) {
    const [confirming, setConfirming] = useState(false);
    const [reason, setReason] = useState('');
    return (
        <>
            <Button size="sm" variant={emphasise ? 'primary' : 'secondary'} loading={pending} disabled={disabled} onClick={() => setConfirming(true)}>
                Roll back
            </Button>
            <Confirm
                open={confirming} title={ROLLBACK_TITLE} note={rollbackNote(kind)} keep="Keep it" act="Roll back"
                onClose={() => setConfirming(false)}
                onAct={() => { setConfirming(false); onConfirm(reason.trim()); setReason(''); }}
            >
                <Textarea
                    className="mt-4" label="Why (optional)" value={reason} rows={2} maxLength={ROLLBACK_REASON_MAX}
                    onChange={(event) => setReason(event.target.value)}
                />
            </Confirm>
        </>
    );
}
