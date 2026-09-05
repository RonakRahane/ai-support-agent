'use client';

import { useState } from 'react';
import { Button } from '@repo/ui/button';

import { AlertTriangle } from '../../../../components/glyphs';
import { LearningStatus } from '../../../../components/LearningStatus';
import { TeachAnswer } from '../../../../components/TeachAnswer';
import { OUTDATED_ADVICE, OUTDATED_TITLE, outdatedModel } from '../../../../features/improvement/conflicts';
import { UPDATE_ACTION, UPDATE_SENT } from '../../../../features/improvement/learning';
import { shortDate } from '../../../../features/improvement/suggestions';
import type { ImprovementSuggestion } from '../../../../lib/api';

export function OutdatedAnswer({ suggestion, agentId, canUpdate }: {
    suggestion: ImprovementSuggestion; agentId: string; canUpdate: boolean;
}) {
    const [editing, setEditing] = useState(false);
    const [sent, setSent] = useState(false);
    const model = outdatedModel(suggestion);
    if (!model) return null;
    const checked = shortDate(suggestion.outdated?.at);

    return (
        <div role="note" className="mt-4 space-y-3 rounded-lg border border-subtle bg-surface-hover/60 p-3.5">
            <p className="flex items-start gap-2 text-[13px] font-medium text-foreground">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                <span>{OUTDATED_TITLE}{checked ? ` · checked ${checked}` : ''}</span>
            </p>
            {model.conflicts.map((conflict) => (
                <div key={conflict.key} className="space-y-1.5 pl-6">
                    <p className="break-words text-[13px] text-foreground">{conflict.heading}</p>
                    {conflict.explanation && <p className="text-[13px] text-muted">{conflict.explanation}</p>}
                    {conflict.excerpt && (
                        <p className="break-words border-l-2 border-subtle pl-3 text-[13px] text-muted">{conflict.excerpt}</p>
                    )}
                </div>
            ))}
            <p className="pl-6 text-[12px] text-muted">{OUTDATED_ADVICE}</p>
            {sent ? (
                <LearningStatus line={UPDATE_SENT} className="pl-6" />
            ) : editing ? (
                <TeachAnswer
                    agentId={agentId} question={suggestion.question} gapId={suggestion.gap_id} groupKey={suggestion.cluster_key}
                    initialAnswer={suggestion.proposed_answer}
                    onTaught={() => { setEditing(false); setSent(true); }} onCancel={() => setEditing(false)}
                />
            ) : canUpdate && (
                <div className="pl-6">
                    <Button size="sm" variant="primary" onClick={() => setEditing(true)}>{UPDATE_ACTION}</Button>
                </div>
            )}
        </div>
    );
}
