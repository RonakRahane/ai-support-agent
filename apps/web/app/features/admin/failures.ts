import type { DeadLetteredJob, PlatformFailures } from '../../lib/api/platform';

export const FAILED_JOBS_SHOWN = 25;

export function jobIdOf(job: DeadLetteredJob): string | null {
    return typeof job.job_id === 'string' && job.job_id ? job.job_id : null;
}

export function withoutJob(data: PlatformFailures, jobId: string): PlatformFailures {
    const jobs = data.dead_lettered_jobs;
    return { ...data, dead_lettered_jobs: jobs && jobs.filter((job) => job.job_id !== jobId) };
}

export function withoutJobs(data: PlatformFailures): PlatformFailures {
    return { ...data, dead_lettered_jobs: [] };
}

export function clearScope(shown: number, limit: number = FAILED_JOBS_SHOWN): string {
    if (shown >= limit) return `This removes every failed job, including any older than the ${shown} shown here.`;
    return shown === 1 ? 'This removes the failed job shown here.' : `This removes the ${shown} failed jobs shown here.`;
}

export function clearedSummary(removed: number): string {
    if (removed === 0) return 'The list was already empty.';
    return removed === 1 ? 'Cleared 1 failed job.' : `Cleared ${removed.toLocaleString()} failed jobs.`;
}
