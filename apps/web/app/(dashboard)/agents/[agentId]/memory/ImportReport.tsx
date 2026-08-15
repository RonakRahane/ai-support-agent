'use client';

import { Button } from '@repo/ui/button';
import type { AgentMemoryImportReport } from '../../../../lib/api';
import { importSummary } from '../../../../features/memory/entries';

export function ImportReport({ report, onDismiss, onFocusReview }: { report: AgentMemoryImportReport; onDismiss: () => void; onFocusReview: () => void }) {
    const summary = importSummary(report);

    return (
        <div className="border-t border-ghost pt-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-[13px] font-medium text-foreground">Import complete</h3>
                <Button size="sm" onClick={onDismiss}>Dismiss</Button>
            </div>
            <div className="flex flex-wrap gap-2">
                {summary.counts.map(({ label, value }) => (
                    <span key={label} className="text-xs px-3 py-1.5 rounded-lg border border-ghost bg-base text-muted">
                        {label} <span className="font-mono text-foreground">{value}</span>
                    </span>
                ))}
            </div>
            <div className={`rounded-lg border p-3 text-[13px] ${summary.downgraded ? 'border-warning/30 bg-warning/5 text-warning' : 'border-ghost bg-base text-muted'}`}>
                {summary.downgradeNote}
            </div>
            {report.created.length > 0 && <Button size="sm" onClick={onFocusReview}>Go to Needs review</Button>}
            {summary.notes.length > 0 && (
                <ul className="space-y-1 text-xs text-muted">
                    {summary.notes.map((entry, i) => <li key={i}><span className="text-foreground">{entry.title}</span> — {entry.note}</li>)}
                </ul>
            )}
            {report.rejected.length > 0 && (
                <div className="space-y-1">
                    <p className="text-xs font-medium text-foreground">Not imported</p>
                    <ul className="space-y-1 text-xs text-danger">
                        {report.rejected.map((r, i) => <li key={i}><span className="text-foreground">{r.title ?? 'Untitled entry'}</span> — {r.reason}</li>)}
                    </ul>
                </div>
            )}
        </div>
    );
}
