'use client';

import { useState } from 'react';
import { AlertTriangle, FilePen, FilePlus2, ShieldAlert, Split } from '../../../../components/glyphs';
import { Badge } from '@repo/ui/badge';
import { Button } from '@repo/ui/button';
import { Card } from '@repo/ui/card';
import { FormattedMessage } from '../../../../components/FormattedMessage';
import { LearningStatus } from '../../../../components/LearningStatus';
import { TeachAnswer } from '../../../../components/TeachAnswer';
import { answerLine, taughtFromSuggestion, teachAction } from '../../../../features/improvement/learning';
import { RowDeleteButton } from '../../../../components/deletes/RowDeleteButton';
import { DELETE_COPY } from '../../../../features/deletes/rows';
import type { KnowledgeGap, LearningSettings, TaughtAnswer } from '../../../../lib/api';
import { asksInWindow, modeConfig, timeAgo, type FailureMode } from '../../../../features/knowledge/gaps';
import { Verification } from './Verification';

// Icons live here because features/knowledge/gaps.ts runs in the Node tests, which have no React.
const MODE_ICON: Record<FailureMode, typeof FilePen> = {
    no_results: FilePlus2,
    below_threshold: FilePen,
    escalated: ShieldAlert,
    conflict: Split,
};

export function GapCard({ gap, windowDays, busy, agentId, learning, onResolve, onDismiss, onRecheck, onDraft, onDelete }: {
    gap: KnowledgeGap; windowDays: number | null; busy: boolean; agentId: string | null; learning: LearningSettings | null;
    onResolve: (id: string) => void; onDismiss: (id: string) => void; onRecheck: (id: string) => void;
    onDraft: (id: string) => void; onDelete: (id: string) => void;
}) {
    const config = modeConfig(gap.failure_mode);
    const Icon = MODE_ICON[gap.failure_mode] ?? AlertTriangle;
    const [teaching, setTeaching] = useState(false);
    const [taught, setTaught] = useState<{ base: KnowledgeGap['answer']; value: TaughtAnswer } | null>(null);
    const answer = taught && taught.base === gap.answer ? taught.value : gap.answer ?? null;
    const teachLabel = teachAction(answer);
    const canTeach = gap.status === 'open' && learning?.enabled === true && agentId !== null && teachLabel !== null;
    const asks = windowDays ? asksInWindow(gap) : gap.occurrence_count;

    return (
        <Card className="group shadow-sm flex items-start gap-4 sm:gap-5">
            <div className="shrink-0 text-center w-14">
                <p className="text-[20px] sm:text-[28px] font-medium text-foreground tracking-tight leading-none">{asks}</p>
                <p className="text-[10px] text-muted uppercase tracking-wider mt-1.5">{asks === 1 ? 'ask' : 'asks'}</p>
                {windowDays && <p className="text-[10px] text-muted mt-0.5">{windowDays} days</p>}
                {windowDays && asks !== gap.occurrence_count && (
                    <p className="text-[10px] text-muted mt-0.5">{gap.occurrence_count} in all</p>
                )}
            </div>

            <div className="min-w-0 flex-1 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                    <p className="text-[14px] text-foreground font-medium leading-relaxed">&ldquo;{gap.question_text}&rdquo;</p>
                    <div className="flex items-center gap-1">
                        <Badge tone={config.tone} icon={<Icon size={12} />}>{config.label}</Badge>
                        <RowDeleteButton label={DELETE_COPY.gap.label} onClick={() => onDelete(gap.id)} className="-my-1" />
                    </div>
                </div>

                <p className="text-[11px] text-muted">
                    First asked {timeAgo(gap.first_seen_at)} · last asked {timeAgo(gap.last_seen_at)}
                    {gap.sample_run_ids.length > 0 && (
                        <> · {gap.sample_run_ids.length} example {gap.sample_run_ids.length === 1 ? 'run' : 'runs'} kept</>
                    )}
                </p>

                {gap.status === 'dismissed' ? (
                    <p className="text-[13px] text-muted bg-base border border-ghost rounded-xl px-3.5 py-3">Dismissed — someone marked this as not a real gap.</p>
                ) : (
                    <p className="text-[13px] text-foreground leading-relaxed bg-base border border-ghost rounded-xl px-3.5 py-3">{config.instruction}</p>
                )}

                <ConflictingSources gap={gap} />

                <DraftContent gap={gap} busy={busy} onDraft={onDraft} />

                <LearningStatus line={answerLine(answer)} />

                {gap.status === 'resolved' && <Verification gap={gap} busy={busy} onRecheck={onRecheck} />}

                {teaching && agentId && (
                    <TeachAnswer
                        agentId={agentId} question={gap.question_text} gapId={gap.id} learning={learning}
                        initialAnswer={answer?.answer}
                        onCancel={() => setTeaching(false)}
                        onTaught={(suggestion) => { setTaught({ base: gap.answer, value: taughtFromSuggestion(suggestion) }); setTeaching(false); }}
                    />
                )}

                {gap.status === 'open' && !teaching && (
                    <div className="flex flex-wrap items-center gap-2 pt-1">
                        {canTeach && <Button variant="primary" onClick={() => setTeaching(true)} disabled={busy}>{teachLabel}</Button>}
                        <Button variant={canTeach ? 'secondary' : 'primary'} onClick={() => onResolve(gap.id)} loading={busy}>I fixed this</Button>
                        <Button variant="ghost" onClick={() => onDismiss(gap.id)} disabled={busy} className="border border-ghost">
                            Not a real gap
                        </Button>
                    </div>
                )}
            </div>
        </Card>
    );
}

// Draft only: auto-adding would let the agent answer from its own guesses.
function DraftContent({ gap, busy, onDraft }: { gap: KnowledgeGap; busy: boolean; onDraft: (id: string) => void }) {
    if (gap.suggested_content) {
        return (
            <div>
                <p className="text-[11px] text-muted uppercase tracking-wider mb-1.5">
                    Draft — edit it, then add it as a source
                </p>
                <div className="max-h-40 overflow-y-auto border-l-2 border-ghost pl-3"><FormattedMessage content={gap.suggested_content} size="sm" /></div>
            </div>
        );
    }
    if (gap.status !== 'open') return null;
    return (
        <button
            onClick={() => onDraft(gap.id)}
            disabled={busy}
            className="text-[12px] text-muted hover:text-foreground underline underline-offset-4 disabled:opacity-50 self-start"
        >
            {busy ? 'Writing a draft…' : 'Draft what to write (no credits used)'}
        </button>
    );
}

function ConflictingSources({ gap }: { gap: KnowledgeGap }) {
    if (gap.failure_mode !== 'conflict') return null;

    const sources = gap.conflicting_sources ?? [];
    if (sources.length === 0) {
        return (
            <p className="text-[12px] text-muted">
                The documents that disagreed were not recorded for this gap. Re-asking
                the question will capture them.
            </p>
        );
    }

    return (
        <div>
            <p className="text-[11px] text-muted uppercase tracking-wider mb-1.5">
                {sources.length === 1 ? 'Source in conflict' : 'Sources in conflict'}
            </p>
            <ul className="space-y-1">
                {sources.map((source, index) => (
                    <li
                        key={source.source_id ?? `${source.title}-${index}`}
                        className="text-[13px] text-foreground border-l-2 border-warning/40 pl-3"
                    >
                        {source.title}
                    </li>
                ))}
            </ul>
            {sources.length === 1 && (
                <p className="text-[11px] text-muted mt-1.5">
                    Only one document was identified — the contradiction may be within it.
                </p>
            )}
        </div>
    );
}
