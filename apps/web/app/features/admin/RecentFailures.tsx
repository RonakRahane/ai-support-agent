'use client';

// Deleting a failed job does not run it again.

import { useState } from 'react';
import { AlertTriangle, Loader2, RotateCw, Trash2 } from '../../components/glyphs';

import { Button } from '@repo/ui/button';
import { Dialog, DialogActions } from '@repo/ui/dialog';
import { EmptyState } from '@repo/ui/empty-state';
import { ErrorState } from '@repo/ui/error-state';
import { IconButton } from '@repo/ui/icon-button';
import { Loading } from '@repo/ui/spinner';
import type { DeadLetteredJob } from '../../lib/api';
import { clearScope, jobIdOf } from './failures';
import { useRecentFailures } from './useRecentFailures';
import { localStamp } from '../../lib/time';

type Failures = ReturnType<typeof useRecentFailures>;

const when = (iso: string | null | undefined) => localStamp(iso, 'unknown');

export function RecentFailures() {
    const failures = useRecentFailures();
    const [confirming, setConfirming] = useState(false);
    const { data, error, loading } = failures;

    if (loading && !data) return <Loading size={18} pad="py-8" className="text-xs" />;
    if (error) return <ErrorState icon={<AlertTriangle size={15} />} message={error} onRetry={failures.refresh} />;
    if (!data) return null;

    const quiet =
        data.dead_lettered_jobs !== null && data.dead_lettered_jobs.length === 0 && data.stranded_agents.length === 0;

    const closeDialog = () => {
        setConfirming(false);
        failures.dismissClearError();
    };

    return (
        <div className="space-y-5">
            <div className="flex items-center justify-end gap-3">
                {failures.notice && (
                    <p role="status" className="mr-auto text-[12px] text-muted">{failures.notice}</p>
                )}
                <Button
                    size="sm" onClick={failures.refresh} loading={loading} disabled={failures.busy}
                    icon={<RotateCw size={13} />}
                >
                    Refresh
                </Button>
            </div>

            {quiet ? (
                <EmptyState
                    title="Nothing needs attention"
                    description="No background job is in the failure list, and every active agent is on an enabled registry model."
                />
            ) : (
                <>
                    <JobsBlock failures={failures} onClearAll={() => setConfirming(true)} />
                    <Block
                        title="Active agents on a model outside the enabled registry"
                        hint="The runtime keeps answering on these models; enable the model or move the agents if it should not."
                        rows={data.stranded_agents.map((row) => ({
                            key: row.model ?? 'none',
                            head: row.model ?? '(no model set)',
                            body: row.problem,
                            meta: `${row.agents} ${row.agents === 1 ? 'agent' : 'agents'}`,
                        }))}
                    />
                </>
            )}

            <Dialog open={confirming} onClose={() => { if (!failures.clearing) closeDialog(); }} title="Clear all failed jobs?">
                <div className="space-y-3">
                    <p>{clearScope(data.dead_lettered_jobs?.length ?? 0)} The jobs are not run again.</p>
                    {failures.clearError && <p className="text-danger" role="alert">{failures.clearError}</p>}
                </div>
                <DialogActions>
                    <Button variant="ghost" onClick={closeDialog} disabled={failures.clearing} className="border border-ghost">
                        Keep them
                    </Button>
                    <Button
                        variant="danger" loading={failures.clearing}
                        onClick={() => void failures.clearAll().then((cleared) => { if (cleared) setConfirming(false); })}
                    >
                        Clear all
                    </Button>
                </DialogActions>
            </Dialog>
        </div>
    );
}

function Heading({ title, hint }: { title: string; hint: string }) {
    return (
        <div className="min-w-0">
            <h3 className="text-[13px] font-medium text-foreground">{title}</h3>
            <p className="mt-0.5 text-[11px] leading-relaxed text-muted">{hint}</p>
        </div>
    );
}

function JobsBlock({ failures, onClearAll }: { failures: Failures; onClearAll: () => void }) {
    const jobs = failures.data?.dead_lettered_jobs ?? null;
    return (
        <div>
            <div className="flex items-start justify-between gap-3">
                <Heading
                    title="Background jobs that gave up"
                    hint="Failed on their last try, or stopped by their time limit. Each one is work that did not happen."
                />
                {jobs !== null && jobs.length > 0 && (
                    <Button
                        size="sm" variant="danger" onClick={onClearAll} disabled={failures.busy}
                        icon={<Trash2 size={13} />} className="shrink-0"
                    >
                        Clear all
                    </Button>
                )}
            </div>
            {jobs === null ? (
                <p className="mt-2 text-[12px] text-danger">The failure list could not be read: Redis did not answer.</p>
            ) : jobs.length === 0 ? (
                <p className="mt-2 text-[12px] text-muted">None.</p>
            ) : (
                <ul className="mt-2 border-t border-ghost">
                    {jobs.map((job, i) => (
                        <JobRow
                            key={`${job.job_id ?? 'job'}-${i}`}
                            job={job}
                            deleting={failures.deleting !== null && failures.deleting === job.job_id}
                            disabled={failures.busy}
                            error={failures.rowError && failures.rowError.jobId === job.job_id ? failures.rowError.message : null}
                            onDelete={failures.remove}
                        />
                    ))}
                </ul>
            )}
        </div>
    );
}

function JobRow({ job, deleting, disabled, error, onDelete }: {
    job: DeadLetteredJob; deleting: boolean; disabled: boolean; error: string | null;
    onDelete: (jobId: string) => void;
}) {
    const id = jobIdOf(job);
    return (
        <li className="flex items-start gap-3 border-b border-ghost py-2.5 last:border-0">
            <div className="min-w-0 flex-1">
                <p className="font-mono text-[12px] text-foreground">{String(job.function ?? 'unknown job')}</p>
                <p className="mt-0.5 break-words text-[12px] leading-relaxed text-danger">{String(job.error ?? '')}</p>
                <p className="mt-0.5 break-all font-mono text-[10px] text-muted">{`${job.job_id ?? ''} · ${when(job.failed_at)}`}</p>
                {error && <p role="alert" className="mt-1 text-[12px] text-danger">{error}</p>}
            </div>
            {id && (
                <IconButton
                    label="Delete this failed job"
                    tone="danger"
                    icon={deleting ? <Loader2 size={13} className="animate-spin" /> : <Trash2 size={13} />}
                    disabled={disabled}
                    aria-busy={deleting || undefined}
                    onClick={() => onDelete(id)}
                />
            )}
        </li>
    );
}

function Block({ title, hint, rows }: {
    title: string; hint: string;
    rows: { key: string; head: string; body: string; meta: string }[];
}) {
    return (
        <div>
            <Heading title={title} hint={hint} />
            {rows.length === 0 ? (
                <p className="mt-2 text-[12px] text-muted">None.</p>
            ) : (
                <ul className="mt-2 border-t border-ghost">
                    {rows.map((row) => (
                        <li key={row.key} className="border-b border-ghost py-2.5 last:border-0">
                            <p className="font-mono text-[12px] text-foreground">{row.head}</p>
                            <p className="mt-0.5 text-[12px] leading-relaxed text-danger">{row.body}</p>
                            <p className="mt-0.5 font-mono text-[10px] text-muted">{row.meta}</p>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    );
}
