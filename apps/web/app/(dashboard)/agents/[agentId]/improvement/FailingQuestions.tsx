'use client';

import Link from 'next/link';
import { useState } from 'react';
import { Button } from '@repo/ui/button';
import { Panel } from '@repo/ui/card';

import { LearningStatus } from '../../../../components/LearningStatus';
import { TeachAnswer } from '../../../../components/TeachAnswer';
import { answerLine, taughtFromSuggestion, teachAction } from '../../../../features/improvement/learning';
import { failingRows, truncationNote, type FailingRow } from '../../../../features/improvement/measure';
import type { FailingQuestions, ImprovementSuggestion, LearningSettings, TaughtAnswer } from '../../../../lib/api';

const HEAD = 'pb-2 text-[12px] font-medium text-muted';
const FIGURE = 'hidden py-3 pl-4 text-right tabular-nums text-foreground sm:table-cell';
const LINK = 'text-foreground underline underline-offset-2 hover:text-muted';

export function FailingQuestionsPanel({ questions, agentId, learning }: {
    questions: FailingQuestions;
    agentId: string;
    learning?: LearningSettings | null;
}) {
    const rows = failingRows(questions, agentId);
    const note = truncationNote(questions);
    const days = questions.window_days || 30;
    const linked = rows.some((row) => row.gapHref !== null);
    const [teaching, setTeaching] = useState<string | null>(null);
    const [taught, setTaught] = useState<Record<string, { base: FailingRow['answer']; value: TaughtAnswer }>>({});
    const answerOf = (row: FailingRow) => {
        const local = taught[row.groupKey];
        return local && local.base === row.answer ? local.value : row.answer;
    };

    return (
        <Panel
            title="Questions that fail most"
            hint="Failed means handed off to a person or given a thumbs-down. Teach an answer once and the agent uses it from then on."
            meta={`Last ${days} days`}
        >
            {rows.length === 0 ? (
                <p className="py-8 text-center text-[13px] text-muted">No failing questions in the last {days} days.</p>
            ) : (
                <table className="w-full text-[13px]">
                    <FailingHead linked={linked} />
                    <tbody className="divide-y divide-ghost">
                        {rows.map((row) => (
                            <FailingRowView
                                key={row.key} row={row} linked={linked} agentId={agentId} learning={learning}
                                answer={answerOf(row)} teaching={teaching === row.key}
                                onTeach={() => setTeaching(row.key)} onCancel={() => setTeaching(null)}
                                onTaught={(suggestion) => {
                                    setTaught((current) => ({
                                        ...current, [row.groupKey]: { base: row.answer, value: taughtFromSuggestion(suggestion) },
                                    }));
                                    setTeaching(null);
                                }}
                            />
                        ))}
                    </tbody>
                </table>
            )}
            {note && <p className="mt-4 text-[12px] text-muted">{note}</p>}
        </Panel>
    );
}

function FailingHead({ linked }: { linked: boolean }) {
    return (
        <thead>
            <tr className="border-b border-ghost">
                <th scope="col" className={`${HEAD} text-left`}>Question</th>
                <th scope="col" className={`${HEAD} hidden pl-4 text-right sm:table-cell`}>Asked</th>
                <th scope="col" className={`${HEAD} hidden pl-4 text-right sm:table-cell`}>Failed</th>
                <th scope="col" className={`${HEAD} hidden whitespace-nowrap pl-4 text-right sm:table-cell`}>Success rate</th>
                <th scope="col" className={`${HEAD} hidden pl-4 sm:table-cell`}><span className="sr-only">Teach</span></th>
                {linked && <th scope="col" className={`${HEAD} pl-4`}><span className="sr-only">Knowledge gap</span></th>}
            </tr>
        </thead>
    );
}

function FailingRowView({ row, linked, agentId, learning, answer, teaching, onTeach, onCancel, onTaught }: {
    row: FailingRow; linked: boolean; agentId: string; learning?: LearningSettings | null;
    answer: FailingRow['answer']; teaching: boolean;
    onTeach: () => void; onCancel: () => void; onTaught: (suggestion: ImprovementSuggestion) => void;
}) {
    const canTeach = learning?.enabled === true;
    const label = teachAction(answer);
    const button = canTeach && label && !teaching ? <Button size="sm" onClick={onTeach}>{label}</Button> : null;

    return (
        <>
            <tr className="align-top">
                <td className="py-3">
                    <p className="line-clamp-2 text-foreground" title={row.question}>{row.question}</p>
                    <p className="mt-1 text-[12px] tabular-nums text-muted sm:hidden">{row.summary}</p>
                    <LearningStatus line={answerLine(answer)} className="mt-2" />
                    <div className="mt-2 sm:hidden">{button}</div>
                </td>
                <td className={FIGURE}>{row.asked}</td>
                <td className={FIGURE}>{row.failed}</td>
                <td className={FIGURE}>{row.success}</td>
                <td className="hidden whitespace-nowrap py-3 pl-4 text-right sm:table-cell">{button}</td>
                {linked && (
                    <td className="whitespace-nowrap py-3 pl-4 text-right">
                        {row.gapHref && (
                            <Link href={row.gapHref} className={LINK}>Open gap</Link>
                        )}
                    </td>
                )}
            </tr>
            {teaching && (
                <tr>
                    <td colSpan={5 + (linked ? 1 : 0)} className="pb-4">
                        <TeachAnswer
                            agentId={agentId} question={row.question} gapId={row.gapId}
                            groupKey={row.groupKey} learning={learning}
                            initialAnswer={answer?.answer}
                            onCancel={onCancel} onTaught={onTaught}
                        />
                    </td>
                </tr>
            )}
        </>
    );
}
