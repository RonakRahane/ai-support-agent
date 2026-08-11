'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { Input, Textarea } from '@repo/ui/field';

import { LearningStatus } from '../../../../components/LearningStatus';
import { agentPath } from '../../../../components/layout/agentRoute';
import {
    LEARN_ACTION, MAX_ANSWER_CHARS, MAX_QUESTION_CHARS, TEACH_AGAIN, answerLine, lastTeamReply, teachAction,
    teachProblem, ticketTaughtFromSuggestion,
} from '../../../../features/improvement/learning';
import { useTicketTeaching } from '../../../../features/improvement/useTicketTeaching';
import { errorMessage, type InboxTicketDetail, type TicketTaught } from '../../../../lib/api';
import { useApi } from '../../../../lib/useApi';

const HINT = 'text-[12px] leading-relaxed text-muted';

type Pending = 'draft' | 'learn' | null;

interface Form {
    question: string;
    answer: string;
    key?: string;
    customerQuestion?: string;
    whyNot?: string;
}

export function TeachFromTicket({ agentId, detail }: { agentId: string; detail: InboxTicketDetail }) {
    const api = useApi();
    const { learning, taught, setTaught } = useTicketTeaching(agentId, detail.ticket_id);
    const [told, setTold] = useState(() => lastTeamReply(detail.transcript));
    const [form, setForm] = useState<Form | null>(null);
    const [pending, setPending] = useState<Pending>(null);
    const [error, setError] = useState<string | null>(null);

    if (!learning?.enabled) return null;

    const run = async (kind: Pending, action: () => Promise<void>) => {
        setPending(kind);
        setError(null);
        try {
            await action();
        } catch (err) {
            setError(errorMessage(err));
        } finally {
            setPending(null);
        }
    };

    const makeDraft = () => run('draft', async () => {
        const draft = await api.draftTeaching(agentId, { ticket_id: detail.ticket_id, answer: told.trim() });
        setForm({
            question: draft.reusable ? draft.question : draft.customer_question,
            answer: draft.reusable ? draft.answer : told.trim(),
            key: draft.group_key, customerQuestion: draft.customer_question,
            ...(draft.reusable ? {} : { whyNot: draft.why_not }),
        });
    });

    const learnIt = (current: Form) => {
        const problem = teachProblem(current.question, current.answer);
        if (problem) {
            setError(problem);
            return;
        }
        void run('learn', async () => {
            const suggestion = await api.teachAnswer(agentId, {
                question: current.question.trim(), answer: current.answer.trim(), ticket_id: detail.ticket_id,
                ...(current.key ? { key: current.key } : {}),
                ...(current.customerQuestion ? { customer_question: current.customerQuestion } : {}),
            });
            setTaught(ticketTaughtFromSuggestion(suggestion));
            setForm(null);
        });
    };

    const teachAgain = taught && teachAction(taught) === TEACH_AGAIN
        ? () => setForm({ question: taught.question, answer: taught.answer ?? '', ...(taught.key ? { key: taught.key } : {}) })
        : null;

    return (
        <Card padding="sm" className="space-y-3">
            {taught && !form ? (
                <p className="text-[13px] font-medium text-foreground">Taught from this ticket</p>
            ) : (
                <div>
                    <p className="text-[13px] font-medium text-foreground">Teach the agent this answer</p>
                    <p className={HINT}>What you told this customer can become the answer the agent gives everyone who asks.</p>
                </div>
            )}
            {form ? (
                <AnswerForm
                    form={form} pending={pending} cancelLabel={taught ? 'Cancel' : 'Skip'}
                    onEdit={(patch) => setForm({ ...form, ...patch })} onLearn={() => learnIt(form)}
                    onCancel={() => { setForm(null); setError(null); }}
                />
            ) : taught ? (
                <TaughtSummary agentId={agentId} taught={taught} onTeachAgain={teachAgain} />
            ) : (
                <ToldForm told={told} pending={pending} onChange={setTold} onDraft={() => void makeDraft()} />
            )}
            {error && <p role="alert" className="text-[12px] text-danger">{error}</p>}
        </Card>
    );
}

function ToldForm({ told, pending, onChange, onDraft }: {
    told: string; pending: Pending; onChange: (value: string) => void; onDraft: () => void;
}) {
    return (
        <div className="space-y-2">
            <Textarea label="What did you tell the customer?" rows={3} value={told} maxLength={MAX_ANSWER_CHARS}
                disabled={pending !== null} placeholder="Paste the reply you sent, even if you sent it by email."
                onChange={(event) => onChange(event.target.value)} />
            <Button size="sm" loading={pending === 'draft'} disabled={pending !== null || !told.trim()} onClick={onDraft}>
                Turn it into an answer
            </Button>
        </div>
    );
}

function AnswerForm({ form, pending, cancelLabel, onEdit, onLearn, onCancel }: {
    form: Form; pending: Pending; cancelLabel: string;
    onEdit: (patch: Partial<Form>) => void; onLearn: () => void; onCancel: () => void;
}) {
    return (
        <div className="space-y-3">
            {form.whyNot && <p className={HINT}>{form.whyNot} You can still write a general answer yourself.</p>}
            <Input label="Customers ask" value={form.question} maxLength={MAX_QUESTION_CHARS} disabled={pending !== null}
                onChange={(event) => onEdit({ question: event.target.value })} />
            <Textarea label="The agent will answer" rows={4} value={form.answer} maxLength={MAX_ANSWER_CHARS}
                disabled={pending !== null} onChange={(event) => onEdit({ answer: event.target.value })}
                hint="This exact text is what goes live, after a check on past customer questions." />
            <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="primary" loading={pending === 'learn'} disabled={pending !== null} onClick={onLearn}>
                    {LEARN_ACTION}
                </Button>
                <Button size="sm" variant="ghost" disabled={pending !== null} onClick={onCancel}>{cancelLabel}</Button>
            </div>
        </div>
    );
}

function TaughtSummary({ agentId, taught, onTeachAgain }: {
    agentId: string; taught: TicketTaught; onTeachAgain: (() => void) | null;
}) {
    return (
        <div className="space-y-3">
            <LearningStatus line={answerLine(taught)} />
            <div className="space-y-1 rounded-lg border border-ghost bg-surface-hover/40 px-3 py-2">
                <p className={HINT}>{taught.question}</p>
                <p className="whitespace-pre-line text-[13px] leading-relaxed text-foreground">{taught.answer}</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
                {onTeachAgain && <Button size="sm" onClick={onTeachAgain}>{TEACH_AGAIN}</Button>}
                <p className={HINT}>
                    {'Follow it on '}
                    <Link href={agentPath(agentId, 'improvement')} className="text-foreground underline underline-offset-2">Improvement</Link>.
                </p>
            </div>
        </div>
    );
}
