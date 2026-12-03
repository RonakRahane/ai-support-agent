'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Badge } from '@repo/ui/badge';
import { Card } from '@repo/ui/card';

import { CollapsibleSection } from '../../../../components/CollapsibleSection';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import { LearningStatus } from '../../../../components/LearningStatus';
import { conflictsModel } from '../../../../features/improvement/conflicts';
import { impactModel } from '../../../../features/improvement/impact';
import { suggestionLine } from '../../../../features/improvement/learning';
import { runningModel, testResultModel } from '../../../../features/improvement/replay';
import {
    FEEDBACK_LABEL, PHRASINGS_LABEL, REPLY_LEAD, answerCard, badgeLabel, cardActions, ruleCard,
    type AnswerCardModel,
} from '../../../../features/improvement/suggestions';
import { useCardWrites } from '../../../../features/improvement/useSuggestions';
import { useTestPlan } from '../../../../features/improvement/useTestPlan';
import type { ImprovementSuggestion, SuggestionEdit } from '../../../../lib/api';
import { ActionRow, type ActionHandlers } from './SuggestionActions';
import { ConflictNotice } from './SuggestionConflicts';
import { CardError, SuggestionEditor } from './SuggestionEditor';
import { ImpactBlock } from './SuggestionImpact';
import { OutdatedAnswer } from './OutdatedAnswer';
import { LearnButton, PlanNote, RunningBlock, TestButton, TestResultBlock } from './SuggestionTest';

const LINK = 'text-foreground underline underline-offset-2 hover:text-muted';
const TICKET = `whitespace-nowrap font-mono ${LINK}`;
// .dark rather than dark:, which follows the OS instead of the app theme.
export const NESTED_CARD = 'p-4 sm:p-5 [.dark_&]:border-subtle';
const LABEL = 'text-[11px] font-medium uppercase tracking-[0.08em] text-muted';
const FOOTER = 'mt-5 flex flex-wrap items-center justify-between gap-x-4 gap-y-3';
const META = 'flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted';

export interface CardHandlers {
    save: (body: SuggestionEdit) => Promise<void>;
    dismiss: () => Promise<void>;
    apply: () => Promise<void>;
    learn: () => Promise<void>;
    rollBack: (reason: string) => Promise<void>;
    test: () => Promise<void>;
}

export interface CardPage {
    agentId: string;
    viewerId: string | null | undefined;
    // True when the plan includes fixing; otherwise only Roll back is offered.
    enabled: boolean;
    now: number;
    testing: boolean;
}

export interface SuggestionCardProps {
    suggestion: ImprovementSuggestion;
    page: CardPage;
    on: CardHandlers;
}

export function SuggestionCard(props: SuggestionCardProps) {
    return props.suggestion.kind === 'rule' ? <RuleCard {...props} /> : <AnswerCard {...props} />;
}

function useCard({ suggestion, page, on }: SuggestionCardProps, openEditor: () => void) {
    const writes = useCardWrites();
    const all = cardActions(suggestion, page.enabled);
    const planKey = [suggestion.status, suggestion.tested_at, suggestion.edited_at, page.testing].join('|');
    const plan = useTestPlan(page.agentId, suggestion.id, all.includes('test') || all.includes('learn'), planKey);
    // Without replay a rule cannot be tested, but an answer can still be learned: it goes live at once.
    const actions = plan.kind === 'unavailable' ? all.filter((action) => action !== 'test') : all;
    const impact = impactModel(suggestion, page.viewerId);
    const running = runningModel(suggestion, page.now);
    const result = testResultModel(suggestion);
    const handlers: ActionHandlers = {
        edit: () => { writes.clear(); openEditor(); },
        apply: () => { void writes.run('apply', on.apply); },
        dismiss: () => { void writes.run('dismiss', on.dismiss); },
        rollBack: (reason) => { void writes.run('rollback', () => on.rollBack(reason)); },
    };
    const footer = (
        <ActionRow
            kind={suggestion.kind} actions={actions} pending={writes.pending}
            emphasiseRollback={impact?.worse ?? false} on={handlers}
            test={(
                <TestButton
                    suggestion={suggestion} plan={plan} pending={writes.pending === 'test'} disabled={writes.pending !== null}
                    onStart={() => { void writes.run('test', on.test); }}
                />
            )}
            learn={(
                <LearnButton
                    plan={plan} pending={writes.pending === 'learn'} disabled={writes.pending !== null}
                    onLearn={() => { void writes.run('learn', on.learn); }}
                />
            )}
        />
    );
    const proof = (
        <>
            <LearningStatus line={suggestionLine(suggestion)} className="mt-4" />
            {running && <RunningBlock model={running} />}
            {result && <TestResultBlock model={result} />}
            {impact && <ImpactBlock model={impact} />}
        </>
    );
    return { writes, actions, plan, footer, proof };
}

function AnswerCard(props: SuggestionCardProps) {
    const { suggestion, page, on } = props;
    const [editing, setEditing] = useState(false);
    const card = useCard(props, () => setEditing(true));
    const model = answerCard(suggestion, page.agentId, page.viewerId);
    const conflicts = conflictsModel(suggestion, page.now);

    return (
        <Card as="li" padding="none" className={NESTED_CARD}>
            <CardTop kind={model.kind} suggestion={suggestion} />
            {editing ? (
                <SuggestionEditor
                    suggestion={suggestion}
                    saving={card.writes.pending === 'save'}
                    error={card.writes.error}
                    onCancel={() => { setEditing(false); card.writes.clear(); }}
                    onSave={(body) => {
                        void card.writes.run('save', () => on.save(body)).then((saved) => { if (saved) setEditing(false); });
                    }}
                />
            ) : (
                <>
                    <h4 className="mt-3 text-[14px] font-medium text-foreground">{model.heading}</h4>
                    <div className="mt-1.5">
                        {model.answer
                            ? <FormattedMessage content={model.answer} size="sm" />
                            : <p className="text-[13px] text-muted">No answer was drafted.</p>}
                    </div>
                </>
            )}
            <OutdatedAnswer suggestion={suggestion} agentId={page.agentId} canUpdate={page.enabled} />
            {(model.reply || model.phrasings.length > 0 || model.feedback.length > 0 || conflicts || suggestion.tested_at || suggestion.status === 'testing') && (
                <CollapsibleSection title="Source ticket & test details" className="mt-4">
                    <div className="space-y-4">
                        {card.proof}
                        <Evidence model={model} />
                        {conflicts && <ConflictNotice model={conflicts} advise={page.enabled} />}
                    </div>
                </CollapsibleSection>
            )}
            {!editing && (card.actions.length > 0 || model.editedBy || model.gapHref) && (
                <div className={FOOTER}>
                    <div className="flex flex-wrap items-center gap-2">{card.footer}</div>
                    <div className={META}>
                        {model.editedBy && <span title={model.editedOn}>Edited by {model.editedBy}</span>}
                        {model.gapHref && <Link href={model.gapHref} className={LINK}>Knowledge gap</Link>}
                    </div>
                </div>
            )}
            {!editing && <PlanNote plan={card.plan} />}
            {!editing && <CardError error={card.writes.error} />}
        </Card>
    );
}

function RuleCard(props: SuggestionCardProps) {
    const { suggestion, page } = props;
    const card = useCard(props, () => undefined);
    const model = ruleCard(suggestion, page.agentId);

    return (
        <Card as="li" padding="none" className={NESTED_CARD}>
            <CardTop kind={model.kind} suggestion={suggestion} />
            <h4 className="mt-3 text-[14px] font-medium text-foreground">{model.title}</h4>
            {model.summary && <p className="mt-1.5 text-[13px] leading-relaxed text-muted">{model.summary}</p>}
            {card.proof}
            {model.ticket && (
                <p className="mt-3 text-[12px] text-muted">
                    {model.ticket.href
                        ? <>Learned from ticket <Link href={model.ticket.href} className={TICKET}>{model.ticket.id}</Link></>
                        : <>Learned from ticket <span className="whitespace-nowrap font-mono">{model.ticket.id}</span> (deleted)</>}
                </p>
            )}
            <div className={FOOTER}>
                <div className="flex flex-wrap items-center gap-2">{card.footer}</div>
                <div className={META}>
                    <Link href={model.memoryHref} className={LINK}>Review in Memory</Link>
                </div>
            </div>
            <PlanNote plan={card.plan} />
            <CardError error={card.writes.error} />
        </Card>
    );
}

function CardTop({ kind, suggestion }: { kind: string; suggestion: ImprovementSuggestion }) {
    return (
        <div className="flex items-center justify-between gap-3">
            <span className="text-[12px] text-muted">{kind}</span>
            <Badge>{badgeLabel(suggestion)}</Badge>
        </div>
    );
}

function Evidence({ model }: { model: AnswerCardModel }) {
    const { reply, phrasings, feedback } = model;
    if (!reply && phrasings.length === 0 && feedback.length === 0) return null;

    return (
        <div className="mt-4 space-y-4 border-t border-ghost pt-4">
            {reply && (
                <div>
                    <p className="text-[12px] text-muted">
                        {REPLY_LEAD}
                        {reply.ticketId && (
                            <>
                                {' on ticket '}
                                {reply.href
                                    ? <Link href={reply.href} className={TICKET}>{reply.ticketId}</Link>
                                    : <span className="whitespace-nowrap font-mono">{reply.ticketId}</span>}
                                {reply.deleted && ' (deleted)'}
                            </>
                        )}
                    </p>
                    {reply.excerpt && (
                        <p className="mt-2 line-clamp-4 border-l-2 border-ghost pl-3 text-[13px] leading-relaxed text-muted" title={reply.excerpt}>
                            {reply.excerpt}
                        </p>
                    )}
                </div>
            )}
            {(phrasings.length > 0 || feedback.length > 0) && (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    {phrasings.length > 0 && <Quotes label={PHRASINGS_LABEL} items={phrasings} />}
                    {feedback.length > 0 && <Quotes label={FEEDBACK_LABEL} items={feedback} />}
                </div>
            )}
        </div>
    );
}

function Quotes({ label, items }: { label: string; items: string[] }) {
    return (
        <div className="min-w-0">
            <p className={LABEL}>{label}</p>
            <ul className="mt-1.5 space-y-1">
                {items.map((item, index) => (
                    <li key={`${index}-${item}`} className="break-words text-[13px] text-foreground">&ldquo;{item}&rdquo;</li>
                ))}
            </ul>
        </div>
    );
}
