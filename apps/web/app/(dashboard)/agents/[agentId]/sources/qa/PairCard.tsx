'use client';

import { useAuth } from '@clerk/nextjs';
import { Card } from '@repo/ui/card';
import Link from 'next/link';
import { useState } from 'react';
import { Loader2 } from '../../../../../components/glyphs';
import { Input, Textarea } from '@repo/ui/field';
import { FormattedMessage } from '../../../../../components/FormattedMessage';

import { citationKey, isTeamPair, teamSourceLead, teamTickets } from '../../../../../features/knowledge/teamPairs';
import { QA_LIMITS, errorMessage, type QAPair, type QAStatus } from '../../../../../lib/api';
import { personLabel } from '../../../../../lib/people';
import { BTN, PRIMARY, locationLabel, whenLabel } from './shared';

const STALE_FROM: Record<QAStatus, string> = {
    draft: 'waiting for review',
    approved: 'approved and answering customers',
    rejected: 'rejected',
    stale: 'already stale',
};

function StaleNote({ pair }: { pair: QAPair }) {
    return (
        <div className="rounded-lg border border-warning/25 bg-warning/5 p-3.5 space-y-1.5 text-[13px] text-warning">
            <p className="font-medium">The document behind this pair was re-indexed{pair.stale_from ? `. Before that it was ${STALE_FROM[pair.stale_from]}` : ''}.</p>
            {pair.stale_reason && <p className="max-w-3xl">{pair.stale_reason}</p>}
            <p className="max-w-3xl">It is not answering customers. Approving re-checks it against the current document; if the passage is gone, generate pairs again.</p>
        </div>
    );
}

function Citations({ pair, documentTitle }: { pair: QAPair; documentTitle: string | null }) {
    if (isTeamPair(pair)) return <TeamSource pair={pair} />;
    return (
        <div className="rounded-lg border border-ghost bg-base p-3 space-y-2">
            <p className="text-[11px] uppercase tracking-wide text-muted">Quoted from {documentTitle ?? 'a document that has since been removed'}</p>
            <ul className="flex flex-wrap gap-1.5">
                {pair.citations.map((citation, index) => (
                    <li key={citationKey(citation, index)} title={citation.title} className="text-[11px] px-2 py-0.5 rounded-lg border border-ghost bg-card text-muted">
                        {locationLabel(citation.page ?? null, citation.heading_path || null)}
                    </li>
                ))}
            </ul>
        </div>
    );
}

function TeamSource({ pair }: { pair: QAPair }) {
    const tickets = teamTickets(pair);
    return (
        <p className="rounded-lg border border-ghost bg-base p-3 text-[12px] text-muted">
            {teamSourceLead(pair)}
            {tickets.map((ticket, index) => (
                <span key={ticket.id}>
                    {index === 0 ? ' ' : ', '}
                    <Link href={ticket.href} className="whitespace-nowrap font-mono text-foreground underline underline-offset-2 hover:text-muted">
                        {ticket.id}
                    </Link>
                </span>
            ))}
        </p>
    );
}

function PairMeta({ pair }: { pair: QAPair }) {
    const team = isTeamPair(pair);
    const { userId } = useAuth();
    return (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-muted">
            {!team && <span>Confidence {(pair.confidence * 100).toFixed(0)}%</span>}
            <span>{team ? 'Added' : 'Generated'} {whenLabel(pair.created_at)}</span>
            {!team && <span>At {locationLabel(pair.page, pair.heading_path)}</span>}
            {pair.approved_by
                ? <span>{pair.status === 'approved' ? 'Approved' : 'Last approved'} by {personLabel(pair.approved_by, userId)} · {whenLabel(pair.approved_at)}</span>
                : <span>Never approved by anyone</span>}
            {pair.indexed && <span className="px-2 py-0.5 rounded-lg border border-success/25 bg-success/5 text-success">Indexed — answering customers</span>}
        </div>
    );
}

export interface PairCardProps {
    pair: QAPair;
    documentTitle: string | null;
    busy: boolean;
    onApprove: () => void;
    onReject: (note: string) => void;
    onSave: (changes: { question?: string; answer?: string; note?: string }) => void;
    onDelete: () => Promise<void>;
}

export function PairCard({ pair, documentTitle, busy, onApprove, onReject, onSave, onDelete }: PairCardProps) {
    const [panel, setPanel] = useState<'edit' | 'reject' | 'delete' | null>(null);
    const toggle = (next: 'edit' | 'reject' | 'delete') => setPanel((p) => (p === next ? null : next));
    // A rejected pair cannot be approved as it stands (the server answers 409); editing reconsiders it.
    const approvable = pair.status === 'draft' || pair.status === 'stale';

    return (
        <Card as="li" className="space-y-3">
            <h3 className="text-[14px] font-medium text-foreground max-w-3xl">{pair.question}</h3>
            <div className="max-w-3xl">
                <FormattedMessage content={pair.answer} size="sm" />
            </div>
            <Citations pair={pair} documentTitle={documentTitle} />
            {pair.status === 'stale' && <StaleNote pair={pair} />}
            <PairMeta pair={pair} />
            {pair.review_note && <p className="text-[11px] text-muted">Note: {pair.review_note}</p>}
            <div className="flex flex-wrap items-center gap-2">
                {approvable && <button onClick={onApprove} disabled={busy} className={PRIMARY}>Approve &amp; index</button>}
                <button onClick={() => toggle('edit')} disabled={busy} className={`${BTN} text-muted`}>{panel === 'edit' ? 'Cancel edit' : 'Edit'}</button>
                {pair.status !== 'rejected' && <button onClick={() => toggle('reject')} disabled={busy} className={`${BTN} text-muted`}>Reject</button>}
                <button onClick={() => toggle('delete')} disabled={busy} className={`${BTN} text-muted hover:text-danger`}>Delete</button>
                {busy && <Loader2 size={14} className="text-muted animate-spin" />}
            </div>
            {panel === 'edit' && <EditForm pair={pair} busy={busy} onSave={(changes) => { setPanel(null); onSave(changes); }} />}
            {panel === 'reject' && <RejectPanel pair={pair} busy={busy} onCancel={() => setPanel(null)} onReject={(note) => { setPanel(null); onReject(note); }} />}
            {panel === 'delete' && <DeleteConfirm pair={pair} busy={busy} onCancel={() => setPanel(null)} onDelete={onDelete} />}
        </Card>
    );
}

function EditForm({ pair, busy, onSave }: { pair: QAPair; busy: boolean; onSave: (changes: { question?: string; answer?: string; note?: string }) => void }) {
    const [question, setQuestion] = useState(pair.question);
    const [answer, setAnswer] = useState(pair.answer);
    const [note, setNote] = useState('');
    const team = isTeamPair(pair);
    const questionChanged = question.trim() !== pair.question;
    const answerChanged = answer.trim() !== pair.answer;
    const changed = questionChanged || answerChanged;

    return (
        <div className="border-t border-ghost pt-3 space-y-2.5">
            <Input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={QA_LIMITS.question} aria-label="Question" placeholder="The question a customer would ask" />
            <Textarea value={answer} onChange={(e) => setAnswer(e.target.value)} maxLength={QA_LIMITS.answer} rows={5} aria-label="Answer" placeholder={team ? 'The answer' : 'The answer, stated only from the passages above'} />
            <Input value={note} onChange={(e) => setNote(e.target.value)} maxLength={QA_LIMITS.note} aria-label="Why this change" placeholder="Why this change (kept with the pair)" />
            {!team && <p className="text-[13px] text-muted max-w-3xl">Your edit is checked against the passages this pair cites. If the document does not support the new wording, the save is refused.</p>}
            {pair.status === 'approved' && (
                <p className="text-[13px] text-warning max-w-3xl">This pair is approved and answering customers. Saving sends it back to Needs review until you approve it again.</p>
            )}
            <button onClick={() => onSave({ question: questionChanged ? question.trim() : undefined, answer: answerChanged ? answer.trim() : undefined, note: note.trim() || undefined })} disabled={busy || !changed || !question.trim() || !answer.trim()} className={PRIMARY}>
                {pair.status === 'approved' ? 'Save and send back to review' : 'Save changes'}
            </button>
        </div>
    );
}

function RejectPanel({ pair, busy, onCancel, onReject }: { pair: QAPair; busy: boolean; onCancel: () => void; onReject: (note: string) => void }) {
    const [note, setNote] = useState('');
    return (
        <div className="border-t border-ghost pt-3 space-y-2.5">
            <p className="text-[13px] text-muted max-w-3xl">
                Rejecting takes this pair out of use{pair.status === 'approved' ? ', so it stops answering customers immediately,' : ''} and keeps it here so the same question is not proposed again.
            </p>
            <Input value={note} onChange={(e) => setNote(e.target.value)} maxLength={QA_LIMITS.note} aria-label="Why this pair is being rejected" placeholder="Why (optional, kept with the pair)" />
            <div className="flex flex-wrap gap-2">
                <button onClick={() => onReject(note.trim())} disabled={busy} className={PRIMARY}>Reject this pair</button>
                <button onClick={onCancel} disabled={busy} className={`${BTN} text-muted`}>Keep it</button>
            </div>
        </div>
    );
}

function DeleteConfirm({ pair, busy, onCancel, onDelete }: { pair: QAPair; busy: boolean; onCancel: () => void; onDelete: () => Promise<void> }) {
    const [error, setError] = useState<string | null>(null);
    const approved = pair.status === 'approved';
    return (
        <div className="rounded-lg border border-danger/20 bg-danger/5 p-3.5 space-y-2 text-[13px]">
            <p className="font-medium text-foreground">Delete this pair permanently?</p>
            <p className="text-muted max-w-3xl">This erases the pair and cannot be undone. To turn it down and keep a record, use Reject instead.</p>
            {approved && <p className="text-warning max-w-3xl">This pair is approved and answering customers, so it cannot be deleted. Reject it first.</p>}
            <div className="flex flex-wrap gap-2">
                <button
                    onClick={() => { setError(null); onDelete().catch((err: unknown) => setError(errorMessage(err))); }}
                    disabled={busy || approved}
                    className={`${BTN} border-danger/30 text-danger hover:bg-danger/10`}
                >Delete permanently</button>
                <button onClick={onCancel} disabled={busy} className={`${BTN} text-muted`}>Keep it</button>
            </div>
            {error && <p className="text-danger max-w-3xl">{error}</p>}
        </div>
    );
}
